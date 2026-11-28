import React, { useEffect, useState } from 'react';
import { X, Send, BookOpen, MessageSquare } from 'lucide-react';
import { api } from '../api';

export default function TopicChat({ isOpen, onClose, initialTopic }) {
  const [topics, setTopics] = useState([]);
  const [selectedTopic, setSelectedTopic] = useState(initialTopic || '');
  const [question, setQuestion] = useState('');
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (isOpen) {
      api
        .getTopics()
        .then((tps) => {
          setTopics(tps);
          if (initialTopic) {
            setSelectedTopic(initialTopic);
          } else if (!selectedTopic && tps.length > 0) {
            setSelectedTopic(tps[0].name);
          }
        })
        .catch(() => {});
    }
  }, [isOpen, initialTopic]);

  if (!isOpen) return null;

  const handleSend = async (e) => {
    e.preventDefault();
    if (!question.trim() || !selectedTopic) return;

    const userMsg = { role: 'user', text: question };
    setMessages((prev) => [...prev, userMsg]);
    const currentQ = question;
    setQuestion('');
    setLoading(true);

    try {
      const res = await api.explainTopic(selectedTopic, currentQ);
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: res.answer,
          citations: res.citations || [],
          excerpts: res.retrieved_excerpts || [],
        },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', text: `Error: ${err.message}`, citations: [] },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-y-0 right-0 w-full sm:w-96 bg-white border-l border-slate-200 shadow-xl z-50 flex flex-col">
      <div className="px-4 py-3.5 border-b border-slate-200 flex items-center justify-between bg-slate-50">
        <div className="flex items-center gap-2">
          <MessageSquare className="w-4 h-4 text-blue-700" />
          <h2 className="font-semibold text-sm text-slate-900">
            Explain This Topic (Grounded)
          </h2>
        </div>
        <button
          onClick={onClose}
          className="p-1 text-slate-400 hover:text-slate-700 rounded-md"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      <div className="p-3 border-b border-slate-200 bg-white">
        <label className="block text-xs font-medium text-slate-500 mb-1">
          Target Syllabus Topic
        </label>
        <select
          value={selectedTopic}
          onChange={(e) => setSelectedTopic(e.target.value)}
          className="w-full px-2.5 py-1.5 border border-slate-300 rounded-md text-sm bg-white"
        >
          {topics.map((t) => (
            <option key={t.id} value={t.name}>
              {t.name}
            </option>
          ))}
        </select>
        <p className="text-[11px] text-slate-500 mt-1.5">
          Answers are strictly retrieved from your uploaded study notes with citations.
        </p>
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-3">
        {messages.length === 0 && (
          <div className="text-center text-xs text-slate-500 py-8">
            Ask a question about <span className="font-semibold">{selectedTopic}</span>. Only your uploaded material will be used.
          </div>
        )}

        {messages.map((m, idx) => (
          <div
            key={idx}
            className={`p-3 rounded-lg text-sm ${
              m.role === 'user'
                ? 'bg-blue-700 text-white ml-8'
                : 'bg-slate-100 text-slate-800 mr-4 border border-slate-200'
            }`}
          >
            <p className="whitespace-pre-wrap leading-relaxed">{m.text}</p>
            {m.citations && m.citations.length > 0 && (
              <div className="mt-2 pt-2 border-t border-slate-200 flex flex-wrap gap-1.5">
                {m.citations.map((c, cIdx) => (
                  <span
                    key={cIdx}
                    className="inline-flex items-center gap-1 text-[11px] px-2 py-0.5 bg-white border border-slate-300 rounded text-slate-700"
                  >
                    <BookOpen className="w-3 h-3 text-blue-700" />
                    {c}
                  </span>
                ))}
              </div>
            )}
          </div>
        ))}

        {loading && (
          <div className="text-xs text-slate-500 italic">
            Retrieving chunks and synthesizing grounded explanation...
          </div>
        )}
      </div>

      <form
        onSubmit={handleSend}
        className="p-3 border-t border-slate-200 bg-white flex items-center gap-2"
      >
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask about this topic..."
          className="flex-1 px-3 py-2 border border-slate-300 rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-blue-600"
        />
        <button
          type="submit"
          disabled={loading || !question.trim()}
          className="p-2 bg-blue-700 text-white rounded-md hover:bg-blue-800 disabled:opacity-50"
        >
          <Send className="w-4 h-4" />
        </button>
      </form>
    </div>
  );
}
