import uuid
from dataclasses import dataclass

import redis.asyncio as redis


@dataclass(frozen=True, slots=True)
class BudgetReservation:
    allowed: bool
    reason: str
    reservation_id: str


LUA_RESERVE_BUDGET = """
local tenant_id, agent_id, session_id = KEYS[1], KEYS[2], KEYS[3]
local estimated_cost_usd = tonumber(ARGV[1])
local daily_limit = tonumber(ARGV[2])
local monthly_limit = tonumber(ARGV[3])
local session_limit = tonumber(ARGV[4])
local reservation_id = ARGV[5]

local daily_key = "budget:daily:" .. tenant_id
local monthly_key = "budget:monthly:" .. tenant_id
local session_key = "budget:session:" .. tenant_id .. ":" .. session_id
local reservation_key = "reservation:" .. reservation_id

local daily_spent = tonumber(redis.call('GET', daily_key) or '0')
local monthly_spent = tonumber(redis.call('GET', monthly_key) or '0')
local session_spent = tonumber(redis.call('GET', session_key) or '0')

if daily_limit > 0 and (daily_spent + estimated_cost_usd) > daily_limit then
  return {'0', 'daily_budget_exceeded', reservation_id}
end

if monthly_limit > 0 and (monthly_spent + estimated_cost_usd) > monthly_limit then
  return {'0', 'monthly_budget_exceeded', reservation_id}
end

if session_limit > 0 and (session_spent + estimated_cost_usd) > session_limit then
  return {'0', 'session_cost_exceeded', reservation_id}
end

redis.call('INCRBYFLOAT', daily_key, estimated_cost_usd)
redis.call('INCRBYFLOAT', monthly_key, estimated_cost_usd)
redis.call('INCRBYFLOAT', session_key, estimated_cost_usd)
redis.call('HSET', reservation_key, 'estimated', tostring(estimated_cost_usd), 'tenant_id', tenant_id,
           'agent_id', agent_id, 'session_id', session_id)
redis.call('EXPIRE', reservation_key, 3600)

return {'1', 'reserved', reservation_id}
"""

LUA_RECONCILE_BUDGET = """
local reservation_id, actual_cost_usd = KEYS[1], tonumber(ARGV[1])
local reservation_key = "reservation:" .. reservation_id

local res = redis.call('HGETALL', reservation_key)
if #res == 0 then
  return {'0', 'reservation_not_found'}
end

local estimated_cost_usd, tenant_id, agent_id, session_id
for i = 1, #res, 2 do
  if res[i] == 'estimated' then
    estimated_cost_usd = tonumber(res[i+1])
  elseif res[i] == 'tenant_id' then
    tenant_id = res[i+1]
  elseif res[i] == 'agent_id' then
    agent_id = res[i+1]
  elseif res[i] == 'session_id' then
    session_id = res[i+1]
  end
end

local refund_amount = estimated_cost_usd - actual_cost_usd
if refund_amount > 0 then
  redis.call('INCRBYFLOAT', 'budget:daily:' .. tenant_id, -refund_amount)
  redis.call('INCRBYFLOAT', 'budget:monthly:' .. tenant_id, -refund_amount)
  redis.call('INCRBYFLOAT', 'budget:session:' .. tenant_id .. ':' .. session_id, -refund_amount)
end

redis.call('DEL', reservation_key)
return {'1', 'reconciled'}
"""

LUA_CHECK_LOOP = """
local tenant_id, agent_id, session_id, payload_hash = KEYS[1], KEYS[2], KEYS[3], KEYS[4]
local max_iterations = tonumber(ARGV[1])
local max_repeats = tonumber(ARGV[2])

local session_key = "loop:session:" .. tenant_id .. ":" .. session_id
local repeat_key = "loop:repeat:" .. tenant_id .. ":" .. agent_id .. ":" .. session_id .. ":" .. payload_hash
local circuit_breaker_key = "loop:breaker:" .. tenant_id .. ":" .. session_id

if redis.call('EXISTS', circuit_breaker_key) == 1 then
  return {'0', 'circuit_breaker_tripped'}
end

local iterations = tonumber(redis.call('INCR', session_key) or 1)
redis.call('EXPIRE', session_key, 86400)

if max_iterations > 0 and iterations > max_iterations then
  redis.call('SET', circuit_breaker_key, 'tripped', 'EX', 3600)
  return {'0', 'max_iterations_exceeded'}
end

local repeats = tonumber(redis.call('INCR', repeat_key) or 1)
redis.call('EXPIRE', repeat_key, 60)

if repeats > max_repeats then
  redis.call('SET', circuit_breaker_key, 'tripped', 'EX', 3600)
  return {'0', 'max_repeats_exceeded'}
end

return {'1', 'allowed'}
"""


class GuardrailState:
    def __init__(self, redis_client: redis.Redis):
        self.redis = redis_client
        self.redis_client = redis_client  # Alias for compatibility
        self._lua_reserve = None
        self._lua_reconcile = None
        self._lua_loop = None

    async def _load_scripts(self) -> None:
        """Load Lua scripts on first use."""
        if self._lua_reserve is None:
            self._lua_reserve = self.redis.register_script(LUA_RESERVE_BUDGET)
        if self._lua_reconcile is None:
            self._lua_reconcile = self.redis.register_script(LUA_RECONCILE_BUDGET)
        if self._lua_loop is None:
            self._lua_loop = self.redis.register_script(LUA_CHECK_LOOP)

    def _decode(self, val):
        return val.decode() if isinstance(val, bytes) else val

    async def reserve_budget(
        self,
        tenant_id: str,
        agent_id: str,
        session_id: str,
        estimated_cost_usd: float,
        daily_limit: float | None = None,
        monthly_limit: float | None = None,
        session_limit: float | None = None,
    ) -> BudgetReservation:
        """Atomically reserve budget across daily/monthly/session limits."""
        await self._load_scripts()
        reservation_id = str(uuid.uuid4())
        result = await self._lua_reserve(
            keys=[tenant_id, agent_id, session_id],
            args=[estimated_cost_usd, daily_limit or 0, monthly_limit or 0, session_limit or 0, reservation_id],
        )
        allowed = int(self._decode(result[0])) == 1
        reason = self._decode(result[1])
        rid = self._decode(result[2])
        return BudgetReservation(allowed, reason, rid)

    async def reconcile_budget(self, reservation_id: str, actual_cost_usd: float) -> tuple[bool, str]:
        """Atomically refund unused budget. Returns (success, reason)."""
        await self._load_scripts()
        result = await self._lua_reconcile(keys=[reservation_id], args=[actual_cost_usd])
        success = int(self._decode(result[0])) == 1
        reason = self._decode(result[1])
        return success, reason

    async def check_and_increment_loop(
        self,
        tenant_id: str,
        agent_id: str,
        session_id: str,
        payload_hash: str,
        max_iterations: int | None = None,
        max_repeats: int = 3,
    ) -> tuple[bool, str]:
        """Atomically check and increment loop counters. Returns (allowed, reason)."""
        await self._load_scripts()
        result = await self._lua_loop(
            keys=[tenant_id, agent_id, session_id, payload_hash],
            args=[max_iterations or 0, max_repeats],
        )
        allowed = int(self._decode(result[0])) == 1
        reason = self._decode(result[1])
        return allowed, reason

    async def reset_session(self, tenant_id: str, session_id: str) -> None:
        """Clean up all budget and loop tracking for a session."""
        async with self.redis.pipeline() as pipe:
            keys_to_delete = await self.redis.keys(f"budget:session:{tenant_id}:{session_id}")
            keys_to_delete.extend(await self.redis.keys(f"loop:session:{tenant_id}:{session_id}"))
            keys_to_delete.extend(await self.redis.keys(f"loop:repeat:{tenant_id}:*:{session_id}:*"))
            keys_to_delete.extend(await self.redis.keys(f"loop:breaker:{tenant_id}:{session_id}"))
            if keys_to_delete:
                for key in keys_to_delete:
                    pipe.delete(key)
                await pipe.execute()

    async def is_session_locked(self, session_id: str) -> bool:
        """Check if session circuit breaker is tripped (locked)."""
        # Circuit breaker key format: loop:breaker:{tenant_id}:{session_id}
        # If ANY circuit breaker exists for this session, it's locked
        breaker_keys = await self.redis.keys(f"loop:breaker:*:{session_id}")
        return len(breaker_keys) > 0

