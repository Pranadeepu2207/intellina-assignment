import React, { useEffect, useState } from 'react';
import {
  Upload as UploadIcon,
  FileText,
  Trash2,
  GitBranch,
  RefreshCw,
  ChevronDown,
  ChevronRight,
  AlertCircle,
  CheckCircle2,
} from 'lucide-react';
import { api } from '../api';

const DOC_TYPE_LABELS = {
  syllabus: 'Syllabus',
  notes: 'Study Material',
  past_paper: 'Past Papers',
};

const DOC_TYPE_STYLES = {
  syllabus: 'bg-blue-50 text-blue-800 border-blue-200',
  notes: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  past_paper: 'bg-amber-50 text-amber-800 border-amber-200',
};

export default function Upload({ onNavigate }) {
  const [documents, setDocuments] = useState([]);
  const [topics, setTopics] = useState([]);
  const [selectedFile, setSelectedFile] = useState(null);
  const [docType, setDocType] = useState('notes');
  const [uploading, setUploading] = useState(false);
  const [buildingMap, setBuildingMap] = useState(false);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const [expandedTopics, setExpandedTopics] = useState({});

  const loadData = async () => {
    try {
      const [docs, tps] = await Promise.all([api.listDocuments(), api.getTopics()]);
      setDocuments(docs);
      setTopics(tps);
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!selectedFile) return;
    setError('');
    setMessage('');
    setUploading(true);
    try {
      const res = await api.uploadDocument(selectedFile, docType);
      setMessage(
        `Uploaded "${res.filename}" (${res.chunk_count} indexed chunks stored in ChromaDB).`
      );
      setSelectedFile(null);
      await loadData();
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (id) => {
    setError('');
    try {
      await api.deleteDocument(id);
      await loadData();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleBuildTopicMap = async () => {
    setError('');
    setMessage('');
    setBuildingMap(true);
    try {
      const res = await api.generateTopics();
      setTopics(res);
      setMessage(
        `Built topic map with ${res.length} syllabus topics and linked past-paper frequencies.`
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setBuildingMap(false);
    }
  };

  const toggleTopic = (id) => {
    setExpandedTopics((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            Study Materials & Topic Map
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            Upload your syllabus, textbook notes, and past exam papers (PDF or TXT) to build a weighted topic map.
          </p>
        </div>
        <button
          onClick={() => onNavigate('quiz')}
          className="px-4 py-2 bg-blue-700 text-white text-sm font-medium rounded-md hover:bg-blue-800 transition-colors self-start"
        >
          Go to Diagnostic Quiz
        </button>
      </div>

      {error && (
        <div className="p-3.5 bg-red-50 border border-red-200 rounded-md flex items-start gap-2.5 text-sm text-red-700">
          <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {message && (
        <div className="p-3.5 bg-emerald-50 border border-emerald-200 rounded-md flex items-start gap-2.5 text-sm text-emerald-800">
          <CheckCircle2 className="w-4 h-4 mt-0.5 shrink-0" />
          <span>{message}</span>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Upload Form & Uploaded Files */}
        <div className="lg:col-span-5 space-y-6">
          <div className="bg-white p-5 border border-slate-200 rounded-lg shadow-sm">
            <h2 className="text-base font-semibold text-slate-900 mb-4 flex items-center gap-2">
              <UploadIcon className="w-4 h-4 text-blue-700" />
              Upload Course File
            </h2>
            <form onSubmit={handleUpload} className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">
                  Document Category
                </label>
                <select
                  value={docType}
                  onChange={(e) => setDocType(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-md text-sm bg-white focus:outline-none focus:ring-2 focus:ring-blue-600"
                >
                  <option value="syllabus">Syllabus</option>
                  <option value="notes">Study Material (Notes / Textbook)</option>
                  <option value="past_paper">Past Papers</option>
                </select>
              </div>

              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">
                  Select File (.pdf or .txt)
                </label>
                <input
                  type="file"
                  accept=".pdf,.txt"
                  onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
                  className="block w-full text-sm text-slate-600 file:mr-3 file:py-2 file:px-3 file:rounded-md file:border file:border-slate-300 file:text-sm file:font-medium file:bg-slate-50 file:text-slate-700 hover:file:bg-slate-100"
                />
              </div>

              <button
                type="submit"
                disabled={!selectedFile || uploading}
                className="w-full py-2 px-4 bg-blue-700 text-white text-sm font-medium rounded-md hover:bg-blue-800 disabled:opacity-50 transition-colors"
              >
                {uploading ? 'Chunking & Indexing...' : 'Upload & Index Document'}
              </button>
            </form>
          </div>

          <div className="bg-white p-5 border border-slate-200 rounded-lg shadow-sm">
            <h2 className="text-base font-semibold text-slate-900 mb-3">
              Uploaded Documents ({documents.length})
            </h2>
            {documents.length === 0 ? (
              <p className="text-sm text-slate-500">No documents uploaded yet.</p>
            ) : (
              <ul className="divide-y divide-slate-100">
                {documents.map((doc) => (
                  <li key={doc.id} className="py-3 flex items-center justify-between gap-3">
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <FileText className="w-4 h-4 text-slate-400 shrink-0" />
                        <span className="text-sm font-medium text-slate-800 truncate">
                          {doc.filename}
                        </span>
                      </div>
                      <div className="flex items-center gap-2 mt-1 ml-6">
                        <span
                          className={`text-xs px-2 py-0.5 rounded border font-medium ${
                            DOC_TYPE_STYLES[doc.doc_type] || 'bg-slate-100 text-slate-700'
                          }`}
                        >
                          {DOC_TYPE_LABELS[doc.doc_type] || doc.doc_type}
                        </span>
                        <span className="text-xs text-slate-500">
                          {doc.chunk_count} chunks
                        </span>
                      </div>
                    </div>
                    <button
                      onClick={() => handleDelete(doc.id)}
                      title="Delete document"
                      className="p-1.5 text-slate-400 hover:text-red-600 rounded-md hover:bg-red-50 transition-colors"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>

        {/* Topic Map */}
        <div className="lg:col-span-7">
          <div className="bg-white p-5 border border-slate-200 rounded-lg shadow-sm">
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 mb-4 pb-3 border-b border-slate-200">
              <div>
                <h2 className="text-base font-semibold text-slate-900 flex items-center gap-2">
                  <GitBranch className="w-4 h-4 text-blue-700" />
                  Syllabus Topic Map & Exam Weightage
                </h2>
                <p className="text-xs text-slate-500 mt-0.5">
                  Past-paper questions are matched via vector similarity to calculate exam frequency.
                </p>
              </div>
              <button
                onClick={handleBuildTopicMap}
                disabled={buildingMap}
                className="flex items-center gap-1.5 px-3 py-2 bg-slate-800 text-white text-xs font-medium rounded-md hover:bg-slate-900 disabled:opacity-50 transition-colors shrink-0"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${buildingMap ? 'animate-spin' : ''}`} />
                {buildingMap ? 'Building Map...' : 'Rebuild Topic Map'}
              </button>
            </div>

            {topics.length === 0 ? (
              <div className="py-10 text-center text-sm text-slate-500">
                Upload a Syllabus and click "Rebuild Topic Map" to extract topics and subtopics.
              </div>
            ) : (
              <div className="space-y-3">
                {topics.map((topic) => {
                  const isExpanded = !!expandedTopics[topic.id];
                  return (
                    <div
                      key={topic.id}
                      className="border border-slate-200 rounded-md overflow-hidden"
                    >
                      <div
                        onClick={() => toggleTopic(topic.id)}
                        className="px-4 py-3 bg-slate-50 flex items-center justify-between cursor-pointer hover:bg-slate-100 transition-colors"
                      >
                        <div className="flex items-center gap-2">
                          {isExpanded ? (
                            <ChevronDown className="w-4 h-4 text-slate-500" />
                          ) : (
                            <ChevronRight className="w-4 h-4 text-slate-500" />
                          )}
                          <span className="font-semibold text-sm text-slate-900">
                            {topic.name}
                          </span>
                        </div>
                        <div className="flex items-center gap-2">
                          <span className="text-xs px-2 py-0.5 bg-white border border-slate-200 rounded text-slate-600">
                            {topic.subtopics.length} subtopics
                          </span>
                          <span className="text-xs px-2 py-0.5 bg-amber-50 border border-amber-200 rounded font-medium text-amber-800">
                            Exam weight: {topic.past_paper_frequency}
                          </span>
                        </div>
                      </div>

                      {isExpanded && (
                        <div className="p-4 bg-white border-t border-slate-200 space-y-3">
                          {topic.subtopics.length > 0 && (
                            <div>
                              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-1.5">
                                Subtopics
                              </p>
                              <ul className="list-disc list-inside text-sm text-slate-700 space-y-1">
                                {topic.subtopics.map((sub, idx) => (
                                  <li key={idx}>{sub}</li>
                                ))}
                              </ul>
                            </div>
                          )}

                          {topic.linked_questions.length > 0 && (
                            <div>
                              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-1.5">
                                Linked Past-Paper Questions ({topic.linked_questions.length})
                              </p>
                              <ul className="space-y-1.5">
                                {topic.linked_questions.map((q, idx) => (
                                  <li
                                    key={idx}
                                    className="text-xs text-slate-700 bg-slate-50 p-2 rounded border border-slate-200"
                                  >
                                    {q}
                                  </li>
                                ))}
                              </ul>
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
