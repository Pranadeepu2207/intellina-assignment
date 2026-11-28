import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  AlertCircle,
  CheckCircle2,
  MessageSquare,
  RotateCw,
  Calendar,
  Activity,
} from 'lucide-react';
import { api } from '../api';

const STATUS_CONFIG = {
  Weak: {
    badge: 'bg-red-100 text-red-800 border-red-300',
    border: 'border-l-4 border-l-red-600',
    bar: 'bg-red-600',
    icon: AlertTriangle,
    iconColor: 'text-red-600',
  },
  Medium: {
    badge: 'bg-amber-100 text-amber-800 border-amber-300',
    border: 'border-l-4 border-l-amber-500',
    bar: 'bg-amber-500',
    icon: AlertCircle,
    iconColor: 'text-amber-600',
  },
  Strong: {
    badge: 'bg-emerald-100 text-emerald-800 border-emerald-300',
    border: 'border-l-4 border-l-emerald-600',
    bar: 'bg-emerald-600',
    icon: CheckCircle2,
    iconColor: 'text-emerald-600',
  },
};

export default function GapReport({ onRetakeTopic, onExplainTopic, onNavigate }) {
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    setLoading(true);
    api
      .getGapReport()
      .then((data) => setReport(data))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="py-16 text-center text-sm text-slate-500">
        Computing diagnostic gap report...
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-4 bg-red-50 border border-red-200 rounded-md text-sm text-red-700">
        {error}
      </div>
    );
  }

  const summary = report?.summary || { total_topics: 0, weak: 0, medium: 0, strong: 0 };
  const topics = report?.topics || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            Diagnostic Gap Report
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            Topics are classified into Weak (&lt;50%), Medium (50-79%), and Strong (&ge;80%) tiers, ordered by revision priority.
          </p>
        </div>
        <button
          onClick={() => onNavigate('revision-plan')}
          className="flex items-center gap-2 px-4 py-2 bg-blue-700 text-white text-sm font-medium rounded-md hover:bg-blue-800 transition-colors self-start"
        >
          <Calendar className="w-4 h-4" />
          Build Revision Plan
        </button>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white p-4 border border-slate-200 rounded-lg shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Total Topics
            </span>
            <Activity className="w-4 h-4 text-slate-400" />
          </div>
          <p className="text-2xl font-bold text-slate-900 mt-2">
            {summary.total_topics}
          </p>
        </div>

        <div className="bg-white p-4 border border-red-200 rounded-lg shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-red-700">
              Weak (Priority)
            </span>
            <AlertTriangle className="w-4 h-4 text-red-600" />
          </div>
          <p className="text-2xl font-bold text-red-700 mt-2">{summary.weak}</p>
        </div>

        <div className="bg-white p-4 border border-amber-200 rounded-lg shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-amber-700">
              Medium
            </span>
            <AlertCircle className="w-4 h-4 text-amber-600" />
          </div>
          <p className="text-2xl font-bold text-amber-700 mt-2">{summary.medium}</p>
        </div>

        <div className="bg-white p-4 border border-emerald-200 rounded-lg shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-emerald-700">
              Strong
            </span>
            <CheckCircle2 className="w-4 h-4 text-emerald-600" />
          </div>
          <p className="text-2xl font-bold text-emerald-700 mt-2">{summary.strong}</p>
        </div>
      </div>

      {/* Topic Diagnosis List */}
      {topics.length === 0 ? (
        <div className="bg-white p-8 border border-slate-200 rounded-lg text-center text-sm text-slate-500">
          No topics diagnosed yet. Upload your syllabus and take a diagnostic quiz first.
        </div>
      ) : (
        <div className="space-y-4">
          {topics.map((item) => {
            const cfg = STATUS_CONFIG[item.status] || STATUS_CONFIG.Weak;
            const StatusIcon = cfg.icon;
            return (
              <div
                key={item.topic_id}
                className={`bg-white p-5 border border-slate-200 rounded-lg shadow-sm ${cfg.border}`}
              >
                <div className="flex flex-col md:flex-row md:items-start md:justify-between gap-4">
                  <div className="space-y-2 flex-1">
                    <div className="flex flex-wrap items-center gap-2.5">
                      <StatusIcon className={`w-5 h-5 ${cfg.iconColor}`} />
                      <h3 className="text-lg font-semibold text-slate-900">
                        {item.topic_name}
                      </h3>
                      <span
                        className={`text-xs px-2.5 py-0.5 rounded border font-semibold ${cfg.badge}`}
                      >
                        {item.status}
                      </span>
                      <span className="text-xs px-2 py-0.5 bg-slate-100 border border-slate-200 rounded text-slate-700">
                        Priority Score: {item.priority_score}
                      </span>
                      <span className="text-xs px-2 py-0.5 bg-slate-100 border border-slate-200 rounded text-slate-700">
                        Past-Paper Appearances: {item.past_paper_frequency}
                      </span>
                    </div>

                    <p className="text-sm text-slate-700 bg-slate-50 p-3 rounded border border-slate-200">
                      <span className="font-semibold text-slate-900">Diagnosis: </span>
                      {item.diagnostic_reason}
                    </p>

                    <div className="flex items-center gap-3 pt-1">
                      <div className="flex-1 max-w-xs bg-slate-200 h-2 rounded overflow-hidden">
                        <div
                          className={`h-full ${cfg.bar}`}
                          style={{ width: `${item.accuracy_pct}%` }}
                        />
                      </div>
                      <span className="text-xs font-medium text-slate-600">
                        {item.total > 0
                          ? `${item.correct}/${item.total} correct (${item.accuracy_pct}%)`
                          : '0 attempts (0%)'}
                      </span>
                    </div>
                  </div>

                  <div className="flex flex-row md:flex-col gap-2 shrink-0">
                    <button
                      onClick={() => onRetakeTopic(item.topic_id)}
                      className="flex items-center justify-center gap-1.5 px-3.5 py-2 bg-blue-700 text-white text-xs font-medium rounded-md hover:bg-blue-800 transition-colors"
                    >
                      <RotateCw className="w-3.5 h-3.5" />
                      {item.total > 0 ? 'Retake Quiz' : 'Take Quiz'}
                    </button>
                    <button
                      onClick={() => onExplainTopic(item.topic_name)}
                      className="flex items-center justify-center gap-1.5 px-3.5 py-2 bg-white border border-slate-300 text-slate-700 text-xs font-medium rounded-md hover:bg-slate-50 transition-colors"
                    >
                      <MessageSquare className="w-3.5 h-3.5" />
                      Explain Topic
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
