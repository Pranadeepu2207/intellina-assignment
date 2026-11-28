import React, { useEffect, useState } from 'react';
import { Calendar, Clock, RefreshCw, AlertCircle, CheckCircle2 } from 'lucide-react';
import { api } from '../api';

const STATUS_BADGE = {
  Weak: 'bg-red-100 text-red-800 border-red-200',
  Medium: 'bg-amber-100 text-amber-800 border-amber-200',
  Strong: 'bg-emerald-100 text-emerald-800 border-emerald-200',
};

export default function RevisionPlan({ onExplainTopic }) {
  const [daysAvailable, setDaysAvailable] = useState(5);
  const [hoursPerDay, setHoursPerDay] = useState(2);
  const [plan, setPlan] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    api
      .getLatestRevisionPlan()
      .then((data) => {
        if (data) {
          setPlan(data);
          setDaysAvailable(data.days_available || 5);
          setHoursPerDay(data.hours_per_day || 2);
        }
      })
      .catch(() => {});
  }, []);

  const handleGenerate = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const res = await api.generateRevisionPlan(
        Number(daysAvailable),
        Number(hoursPerDay)
      );
      setPlan(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">
          Adaptive Revision Plan
        </h1>
        <p className="text-sm text-slate-600 mt-1">
          Prioritized using <code className="px-1.5 py-0.5 bg-slate-100 rounded text-xs">Priority = (1 - Accuracy) * (1 + Exam_Weightage * 0.2)</code>. Retaking quizzes and improving scores automatically updates this schedule.
        </p>
      </div>

      {error && (
        <div className="p-3.5 bg-red-50 border border-red-200 rounded-md flex items-start gap-2.5 text-sm text-red-700">
          <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Time Constraints Form */}
      <form
        onSubmit={handleGenerate}
        className="bg-white p-5 border border-slate-200 rounded-lg shadow-sm flex flex-col sm:flex-row sm:items-end gap-4"
      >
        <div className="flex-1">
          <label className="block text-sm font-medium text-slate-700 mb-1">
            Days Until Exam
          </label>
          <input
            type="number"
            min={1}
            max={90}
            value={daysAvailable}
            onChange={(e) => setDaysAvailable(e.target.value)}
            className="w-full px-3 py-2 border border-slate-300 rounded-md text-sm"
          />
        </div>

        <div className="flex-1">
          <label className="block text-sm font-medium text-slate-700 mb-1">
            Study Hours Per Day
          </label>
          <input
            type="number"
            min={0.5}
            max={16}
            step={0.5}
            value={hoursPerDay}
            onChange={(e) => setHoursPerDay(e.target.value)}
            className="w-full px-3 py-2 border border-slate-300 rounded-md text-sm"
          />
        </div>

        <button
          type="submit"
          disabled={loading}
          className="flex items-center justify-center gap-2 px-5 py-2 bg-blue-700 text-white text-sm font-medium rounded-md hover:bg-blue-800 disabled:opacity-50 transition-colors"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          {loading ? 'Generating...' : plan ? 'Recalculate Plan' : 'Generate Plan'}
        </button>
      </form>

      {plan && (
        <div className="space-y-6">
          {/* Priority Queue Summary */}
          <div className="bg-white p-5 border border-slate-200 rounded-lg shadow-sm">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-base font-semibold text-slate-900">
                Active Revision Queue ({plan.total_hours} Total Hours)
              </h2>
              <span className="text-xs text-slate-500 flex items-center gap-1">
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                Strong mastered topics are excluded or minimized
              </span>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              {plan.prioritized_topics?.map((t, idx) => (
                <div
                  key={t.topic_id || idx}
                  className="p-3 bg-slate-50 border border-slate-200 rounded-md flex items-center justify-between"
                >
                  <div className="min-w-0">
                    <p className="text-sm font-semibold text-slate-900 truncate">
                      {idx + 1}. {t.topic_name}
                    </p>
                    <p className="text-xs text-slate-500">
                      Accuracy: {t.accuracy_pct}% | Priority: {t.priority_score}
                    </p>
                  </div>
                  <span
                    className={`text-xs px-2 py-0.5 rounded border font-medium shrink-0 ${
                      STATUS_BADGE[t.status] || ''
                    }`}
                  >
                    {t.status}
                  </span>
                </div>
              ))}
            </div>
          </div>

          {/* Day-by-Day Schedule */}
          <div className="space-y-4">
            {plan.schedule?.map((day) => (
              <div
                key={day.day}
                className="bg-white border border-slate-200 rounded-lg shadow-sm overflow-hidden"
              >
                <div className="px-5 py-3 bg-slate-50 border-b border-slate-200 flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Calendar className="w-4 h-4 text-blue-700" />
                    <span className="font-semibold text-sm text-slate-900">
                      Day {day.day}
                    </span>
                  </div>
                  <span className="text-xs font-medium text-slate-600 flex items-center gap-1">
                    <Clock className="w-3.5 h-3.5" />
                    {day.total_hours} hrs scheduled
                  </span>
                </div>

                <div className="divide-y divide-slate-100">
                  {day.tasks?.map((task, tIdx) => (
                    <div
                      key={tIdx}
                      className="p-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3"
                    >
                      <div className="space-y-1 flex-1">
                        <div className="flex items-center gap-2">
                          <span className="font-semibold text-sm text-slate-900">
                            {task.topic_name}
                          </span>
                          <span
                            className={`text-xs px-2 py-0.5 rounded border font-medium ${
                              STATUS_BADGE[task.status] || ''
                            }`}
                          >
                            {task.status}
                          </span>
                          <span className="text-xs text-slate-500 font-medium">
                            ({task.hours_allocated} hrs)
                          </span>
                        </div>
                        <p className="text-sm text-slate-600">{task.focus_areas}</p>
                      </div>
                      <button
                        onClick={() => onExplainTopic(task.topic_name)}
                        className="px-3 py-1.5 text-xs font-medium border border-slate-300 text-slate-700 rounded-md hover:bg-slate-50 transition-colors self-start sm:self-center shrink-0"
                      >
                        Study with Tutor
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
