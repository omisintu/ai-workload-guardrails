'use client';

import React from 'react';
import { DollarSign, AlertCircle, Lock, Key } from 'lucide-react';
import { MetricsSummary } from '@/lib/api';

interface KPICardsProps {
  metrics: MetricsSummary | null;
  loading: boolean;
}

export function KPICards({ metrics, loading }: KPICardsProps) {
  if (loading || !metrics) {
    return (
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4">
        {[...Array(4)].map((_, i) => (
          <div key={i} className="card animate-pulse">
            <div className="h-8 bg-slate-200 rounded mb-2"></div>
            <div className="h-6 bg-slate-100 rounded w-20"></div>
          </div>
        ))}
      </div>
    );
  }

  const kpis = [
    {
      title: "Today's Spend",
      value: `$${metrics.total_spend_today_usd.toFixed(2)}`,
      icon: DollarSign,
      color: 'text-blue-600',
      subtitle: `Month: $${metrics.total_spend_month_usd.toFixed(2)}`,
    },
    {
      title: 'Budget Remaining',
      value: metrics.blocked_requests_today === 0 ? 'Available' : 'Exceeded',
      icon: AlertCircle,
      color: metrics.blocked_requests_today === 0 ? 'text-green-600' : 'text-red-600',
      subtitle: `Blocked: ${metrics.blocked_requests_today}`,
    },
    {
      title: 'Loop Breakers Tripped',
      value: metrics.active_tripped_sessions.toString(),
      icon: Lock,
      color: 'text-orange-600',
      subtitle: `${metrics.allowed_requests_today} allowed today`,
    },
    {
      title: 'STS Credentials',
      value: metrics.sts_credentials_issued_today.toString(),
      icon: Key,
      color: 'text-purple-600',
      subtitle: `Issued today`,
    },
  ];

  return (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4">
      {kpis.map((kpi, i) => {
        const Icon = kpi.icon;
        return (
          <div key={i} className="card">
            <div className="flex items-start justify-between">
              <div>
                <p className="text-xs font-medium text-slate-600">{kpi.title}</p>
                <p className={`text-2xl font-bold ${kpi.color} mt-1`}>{kpi.value}</p>
                <p className="text-xs text-slate-500 mt-2">{kpi.subtitle}</p>
              </div>
              <Icon className={`w-6 h-6 ${kpi.color} opacity-20`} />
            </div>
          </div>
        );
      })}
    </div>
  );
}
