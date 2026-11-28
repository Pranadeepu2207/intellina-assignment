import React, { useEffect, useState } from 'react';
import {
  CheckSquare,
  FileCheck,
  AlertCircle,
  CheckCircle2,
  XCircle,
  BookOpen,
  Play,
} from 'lucide-react';
import { api } from '../api';

export default function Quiz({ preselectedTopicId, onNavigate }) {
  const [topics, setTopics] = useState([]);
  const [selectedTopicIds, setSelectedTopicIds] = useState([]);
  const [questionsPerTopic, setQuestionsPerTopic] = useState(2);
  const [questions, setQuestions] = useState([]);
  const [answers, setAnswers] = useState({});
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    api
      .getTopics()
      .then((tps) => {
        setTopics(tps);
        if (preselectedTopicId) {
          setSelectedTopicIds([preselectedTopicId]);
        } else {
          setSelectedTopicIds(tps.map((t) => t.id));
        }
      })
      .catch((err) => setError(err.message));
  }, [preselectedTopicId]);

  const toggleTopic = (id) => {
    setSelectedTopicIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const handleGenerate = async () => {
    setError('');
    setResult(null);
    setAnswers({});
    setLoading(true);
    try {
      const res = await api.generateQuiz(
        selectedTopicIds.length > 0 ? selectedTopicIds : null,
        questionsPerTopic
      );
      setQuestions(res.questions || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleSelectOption = (questionId, option) => {
    setAnswers((prev) => ({ ...prev, [questionId]: option }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const payload = questions.map((q) => ({
        question_id: q.id,
        topic_id: q.topic_id,
        topic_name: q.topic_name,
        question: q.question,
        question_type: q.question_type,
        options: q.options,
        correct_answer: q.correct_answer,
        student_answer: answers[q.id] || '',
        citation: q.citation,
        source_excerpt: q.source_excerpt || '',
      }));
      const res = await api.submitQuiz(payload);
      setResult(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  const answeredCount = questions.filter((q) => answers[q.id]).length;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Diagnostic Quiz</h1>
        <p className="text-sm text-slate-600 mt-1">
          Every question is generated strictly from your uploaded study material and tagged with its exact source citation.
        </p>
      </div>

      {error && (
        <div className="p-3.5 bg-red-50 border border-red-200 rounded-md flex items-start gap-2.5 text-sm text-red-700">
          <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Quiz Configuration */}
      <div className="bg-white p-5 border border-slate-200 rounded-lg shadow-sm space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div>
            <h2 className="text-base font-semibold text-slate-900 flex items-center gap-2">
              <CheckSquare className="w-4 h-4 text-blue-700" />
              Select Topics to Test
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Choose all topics for a full diagnosis or focus on specific weak areas.
            </p>
          </div>
          <div className="flex items-center gap-3">
            <label className="text-xs font-medium text-slate-600">
              Questions per topic:
            </label>
            <select
              value={questionsPerTopic}
              onChange={(e) => setQuestionsPerTopic(Number(e.target.value))}
              className="px-2.5 py-1.5 border border-slate-300 rounded-md text-sm bg-white"
            >
              <option value={1}>1</option>
              <option value={2}>2</option>
              <option value={3}>3</option>
            </select>
            <button
              onClick={handleGenerate}
              disabled={loading || selectedTopicIds.length === 0}
              className="flex items-center gap-1.5 px-4 py-2 bg-blue-700 text-white text-sm font-medium rounded-md hover:bg-blue-800 disabled:opacity-50 transition-colors"
            >
              <Play className="w-4 h-4" />
              {loading ? 'Generating...' : 'Generate Quiz'}
            </button>
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          {topics.map((t) => {
            const active = selectedTopicIds.includes(t.id);
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => toggleTopic(t.id)}
                className={`px-3 py-1.5 text-xs font-medium rounded-md border transition-colors ${
                  active
                    ? 'bg-blue-50 border-blue-300 text-blue-800'
                    : 'bg-white border-slate-200 text-slate-600 hover:bg-slate-50'
                }`}
              >
                {t.name}
              </button>
            );
          })}
        </div>
      </div>

      {/* Active Quiz Questions */}
      {questions.length > 0 && !result && (
        <form onSubmit={handleSubmit} className="space-y-4">
          {questions.map((q, idx) => (
            <div
              key={q.id}
              className="bg-white p-5 border border-slate-200 rounded-lg shadow-sm space-y-3"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-semibold uppercase tracking-wide text-blue-700">
                  Question {idx + 1} - {q.topic_name}
                </span>
                <span className="inline-flex items-center gap-1.5 text-xs px-2.5 py-1 bg-slate-100 border border-slate-200 rounded text-slate-700 font-medium">
                  <BookOpen className="w-3.5 h-3.5 text-slate-500" />
                  Source: {q.citation}
                </span>
              </div>

              <p className="text-sm font-medium text-slate-900">{q.question}</p>

              <div className="space-y-2 pt-1">
                {q.options.map((opt, oIdx) => {
                  const isSelected = answers[q.id] === opt;
                  return (
                    <label
                      key={oIdx}
                      className={`flex items-start gap-3 p-3 rounded-md border cursor-pointer text-sm transition-colors ${
                        isSelected
                          ? 'bg-blue-50 border-blue-400 text-slate-900'
                          : 'bg-white border-slate-200 text-slate-700 hover:bg-slate-50'
                      }`}
                    >
                      <input
                        type="radio"
                        name={`q_${q.id}`}
                        value={opt}
                        checked={isSelected}
                        onChange={() => handleSelectOption(q.id, opt)}
                        className="mt-0.5 text-blue-700"
                      />
                      <span>{opt}</span>
                    </label>
                  );
                })}
              </div>
            </div>
          ))}

          <div className="flex items-center justify-between bg-white p-4 border border-slate-200 rounded-lg">
            <span className="text-sm text-slate-600">
              Answered {answeredCount} of {questions.length} questions
            </span>
            <button
              type="submit"
              disabled={submitting || answeredCount < questions.length}
              className="px-5 py-2.5 bg-blue-700 text-white text-sm font-medium rounded-md hover:bg-blue-800 disabled:opacity-50 transition-colors"
            >
              {submitting ? 'Evaluating Answers...' : 'Submit & Grade Quiz'}
            </button>
          </div>
        </form>
      )}

      {/* Evaluation Results */}
      {result && (
        <div className="space-y-4">
          <div className="bg-white p-5 border border-slate-200 rounded-lg shadow-sm flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
            <div className="flex items-center gap-3">
              <div className="p-2.5 bg-blue-50 text-blue-700 rounded-lg">
                <FileCheck className="w-6 h-6" />
              </div>
              <div>
                <h2 className="text-lg font-bold text-slate-900">
                  Quiz Score: {result.total_correct} / {result.total_questions} (
                  {result.overall_accuracy_pct}%)
                </h2>
                <p className="text-sm text-slate-600">
                  Your Gap Report and Revision Plan priorities have been updated.
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2.5">
              <button
                onClick={() => onNavigate('gap-report')}
                className="px-4 py-2 bg-blue-700 text-white text-sm font-medium rounded-md hover:bg-blue-800 transition-colors"
              >
                View Gap Report
              </button>
              <button
                onClick={() => onNavigate('revision-plan')}
                className="px-4 py-2 bg-slate-800 text-white text-sm font-medium rounded-md hover:bg-slate-900 transition-colors"
              >
                Update Revision Plan
              </button>
            </div>
          </div>

          {result.evaluated_answers.map((ev, idx) => (
            <div
              key={ev.question_id || idx}
              className={`p-5 bg-white border rounded-lg shadow-sm space-y-2.5 ${
                ev.is_correct ? 'border-emerald-200' : 'border-red-200'
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  {ev.is_correct ? (
                    <CheckCircle2 className="w-5 h-5 text-emerald-600" />
                  ) : (
                    <XCircle className="w-5 h-5 text-red-600" />
                  )}
                  <span
                    className={`text-sm font-semibold ${
                      ev.is_correct ? 'text-emerald-800' : 'text-red-800'
                    }`}
                  >
                    {ev.is_correct ? 'Correct' : 'Incorrect'} - {ev.topic_name}
                  </span>
                </div>
                <span className="text-xs px-2.5 py-1 bg-slate-100 border border-slate-200 rounded text-slate-700">
                  Citation: {ev.citation}
                </span>
              </div>

              <p className="text-sm font-medium text-slate-900">{ev.question}</p>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
                <div className="p-2.5 bg-slate-50 border border-slate-200 rounded">
                  <span className="font-semibold text-slate-500 block">
                    Your Answer:
                  </span>
                  <span className="text-slate-800">{ev.student_answer}</span>
                </div>
                <div className="p-2.5 bg-emerald-50 border border-emerald-200 rounded">
                  <span className="font-semibold text-emerald-700 block">
                    Correct Answer:
                  </span>
                  <span className="text-emerald-900">{ev.correct_answer}</span>
                </div>
              </div>

              <div className="p-3 bg-slate-50 border border-slate-200 rounded text-sm text-slate-700">
                <span className="font-semibold text-slate-900">Explanation: </span>
                {ev.explanation}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
