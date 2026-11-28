import React, { useEffect, useState } from 'react';
import { TrendingUp, Layers, Database, Cpu, CheckCircle2 } from 'lucide-react';
import { api } from '../api';

export default function Dashboard() {
  const [attempts, setAttempts] = useState([]);
  const [ragInfo, setRagInfo] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([api.getQuizAttempts(), api.getRagArchitecture()])
      .then(([attData, ragData]) => {
        setAttempts(attData);
        setRagInfo(ragData);
      })
      .finally(() => setLoading(false));
  }, []);

  // Group attempts by topic for progression comparison
  const byTopic = attempts.reduce((acc, item) => {
    if (!acc[item.topic_name]) acc[item.topic_name] = [];
    acc[item.topic_name].push(item);
    return acc;
  }, {});

  if (loading) {
    return (
      <div className="py-16 text-center text-sm text-slate-500">
        Loading progress dashboard...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Progress Dashboard</h1>
        <p className="text-sm text-slate-600 mt-1">
          Track score improvement across diagnostic quiz attempts and inspect the separated RAG architecture.
        </p>
      </div>

      {/* Topic-by-Topic Progression */}
      <div className="bg-white p-5 border border-slate-200 rounded-lg shadow-sm space-y-4">
        <div className="flex items-center gap-2">
          <TrendingUp className="w-5 h-5 text-blue-700" />
          <h2 className="text-base font-semibold text-slate-900">
            Score Progression by Topic
          </h2>
        </div>

        {Object.keys(byTopic).length === 0 ? (
          <p className="text-sm text-slate-500 py-4">
            No quiz attempts recorded yet. Take a diagnostic quiz to start tracking progress.
          </p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {Object.entries(byTopic).map(([topicName, list]) => {
              const first = list[0];
              const latest = list[list.length - 1];
              const delta = Math.round((latest.accuracy_pct - first.accuracy_pct) * 10) / 10;

              return (
                <div
                  key={topicName}
                  className="p-4 border border-slate-200 rounded-md bg-slate-50 space-y-3"
                >
                  <div className="flex items-center justify-between">
                    <h3 className="font-semibold text-sm text-slate-900">
                      {topicName}
                    </h3>
                    {list.length > 1 && (
                      <span
                        className={`text-xs font-semibold px-2 py-0.5 rounded ${
                          delta >= 0
                            ? 'bg-emerald-100 text-emerald-800'
                            : 'bg-red-100 text-red-800'
                        }`}
                      >
                        {delta >= 0 ? `+${delta}%` : `${delta}%`} change
                      </span>
                    )}
                  </div>

                  <div className="space-y-2">
                    {list.map((att) => (
                      <div key={att.id} className="flex items-center gap-3 text-xs">
                        <span className="w-20 text-slate-600 font-medium shrink-0">
                          Attempt {att.attempt_number}
                        </span>
                        <div className="flex-1 bg-slate-200 h-2.5 rounded overflow-hidden">
                          <div
                            className={`h-full ${
                              att.accuracy_pct >= 80
                                ? 'bg-emerald-600'
                                : att.accuracy_pct >= 50
                                ? 'bg-amber-500'
                                : 'bg-red-600'
                            }`}
                            style={{ width: `${att.accuracy_pct}%` }}
                          />
                        </div>
                        <span className="w-14 text-right font-semibold text-slate-800">
                          {att.accuracy_pct}%
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Attempt History Table */}
      {attempts.length > 0 && (
        <div className="bg-white border border-slate-200 rounded-lg shadow-sm overflow-hidden">
          <div className="px-5 py-3.5 border-b border-slate-200">
            <h2 className="text-base font-semibold text-slate-900">
              Attempt History ({attempts.length})
            </h2>
          </div>
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50">
                <tr>
                  <th className="px-4 py-2.5 text-left text-xs font-semibold text-slate-600 uppercase">
                    Topic
                  </th>
                  <th className="px-4 py-2.5 text-left text-xs font-semibold text-slate-600 uppercase">
                    Attempt
                  </th>
                  <th className="px-4 py-2.5 text-left text-xs font-semibold text-slate-600 uppercase">
                    Score
                  </th>
                  <th className="px-4 py-2.5 text-left text-xs font-semibold text-slate-600 uppercase">
                    Accuracy
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {attempts
                  .slice()
                  .reverse()
                  .map((a) => (
                    <tr key={a.id}>
                      <td className="px-4 py-2.5 font-medium text-slate-900">
                        {a.topic_name}
                      </td>
                      <td className="px-4 py-2.5 text-slate-600">
                        #{a.attempt_number}
                      </td>
                      <td className="px-4 py-2.5 text-slate-600">
                        {a.correct_answers} / {a.total_questions}
                      </td>
                      <td className="px-4 py-2.5 font-semibold text-slate-900">
                        {a.accuracy_pct}%
                      </td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Mandatory RAG Architecture Explanation */}
      {ragInfo && (
        <div className="bg-white p-5 border border-slate-200 rounded-lg shadow-sm space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Layers className="w-5 h-5 text-blue-700" />
              <h2 className="text-base font-semibold text-slate-900">
                RAG Architecture: Retrieval vs. Generation
              </h2>
            </div>
            <span className="inline-flex items-center gap-1.5 text-xs px-2.5 py-1 rounded border bg-slate-50 border-slate-200 text-slate-700 font-medium">
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
              {ragInfo.llm_configured
                ? 'Gemini API Connected'
                : 'Grounded Extractive Mode (Add GEMINI_API_KEY in .env for live LLM)'}
            </span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="p-4 bg-slate-50 border border-slate-200 rounded-md space-y-1.5">
              <div className="flex items-center gap-2 font-semibold text-sm text-slate-900">
                <Database className="w-4 h-4 text-blue-700" />
                {ragInfo.stage_a_retrieval.name}
              </div>
              <p className="text-xs text-slate-600 leading-relaxed">
                {ragInfo.stage_a_retrieval.description}
              </p>
            </div>

            <div className="p-4 bg-slate-50 border border-slate-200 rounded-md space-y-1.5">
              <div className="flex items-center gap-2 font-semibold text-sm text-slate-900">
                <Cpu className="w-4 h-4 text-emerald-700" />
                {ragInfo.stage_b_generation.name}
              </div>
              <p className="text-xs text-slate-600 leading-relaxed">
                {ragInfo.stage_b_generation.description}
              </p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
