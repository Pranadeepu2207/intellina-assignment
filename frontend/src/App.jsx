import React, { useState, useEffect } from 'react';
import {
  BookOpen,
  Upload as UploadIcon,
  CheckSquare,
  Activity,
  Calendar,
  TrendingUp,
  MessageSquare,
  LogOut,
} from 'lucide-react';
import { getToken, getStoredUser, clearAuth, api } from './api';
import Login from './pages/Login';
import Upload from './pages/Upload';
import Quiz from './pages/Quiz';
import GapReport from './pages/GapReport';
import RevisionPlan from './pages/RevisionPlan';
import Dashboard from './pages/Dashboard';
import TopicChat from './components/TopicChat';

const NAV_ITEMS = [
  { id: 'gap-report', label: 'Gap Report', icon: Activity },
  { id: 'upload', label: 'Materials & Topics', icon: UploadIcon },
  { id: 'quiz', label: 'Diagnostic Quiz', icon: CheckSquare },
  { id: 'revision-plan', label: 'Revision Plan', icon: Calendar },
  { id: 'dashboard', label: 'Progress', icon: TrendingUp },
];

export default function App() {
  const [user, setUser] = useState(() => (getToken() ? getStoredUser() : null));
  const [activeTab, setActiveTab] = useState('gap-report');
  const [quizTopicId, setQuizTopicId] = useState(null);
  const [chatOpen, setChatOpen] = useState(false);
  const [chatTopic, setChatTopic] = useState('');

  useEffect(() => {
    const onExpired = () => setUser(null);
    window.addEventListener('gapfinder-auth-expired', onExpired);
    if (getToken()) {
      api
        .me()
        .then((u) => setUser(u))
        .catch(() => setUser(null));
    }
    return () => window.removeEventListener('gapfinder-auth-expired', onExpired);
  }, []);

  if (!user) {
    return (
      <Login
        onLoginSuccess={(u) => {
          setUser(u);
          setActiveTab('gap-report');
        }}
      />
    );
  }

  const handleLogout = () => {
    clearAuth();
    setUser(null);
  };

  const handleRetakeTopic = (topicId) => {
    setQuizTopicId(topicId);
    setActiveTab('quiz');
  };

  const handleExplainTopic = (topicName) => {
    setChatTopic(topicName);
    setChatOpen(true);
  };

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col">
      {/* Top Navigation */}
      <header className="bg-white border-b border-slate-200 sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 bg-blue-700 text-white rounded-md flex items-center justify-center">
              <BookOpen className="w-4 h-4" />
            </div>
            <span className="font-bold text-slate-900 tracking-tight">
              GapFinder AI
            </span>
          </div>

          <nav className="hidden md:flex items-center gap-1">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => {
                    if (item.id === 'quiz') setQuizTopicId(null);
                    setActiveTab(item.id);
                  }}
                  className={`flex items-center gap-1.5 px-3 py-2 rounded-md text-sm font-medium transition-colors ${
                    active
                      ? 'bg-blue-50 text-blue-800'
                      : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                  }`}
                >
                  <Icon className="w-4 h-4" />
                  <span>{item.label}</span>
                </button>
              );
            })}
          </nav>

          <div className="flex items-center gap-2.5">
            <button
              onClick={() => setChatOpen(true)}
              className="flex items-center gap-1.5 px-3 py-1.5 bg-slate-800 text-white text-xs font-medium rounded-md hover:bg-slate-900 transition-colors"
            >
              <MessageSquare className="w-3.5 h-3.5" />
              <span>Explain Topic</span>
            </button>

            <div className="hidden sm:flex items-center gap-2 pl-2 border-l border-slate-200">
              <span className="text-xs font-medium text-slate-700">
                {user.name}
              </span>
              <button
                onClick={handleLogout}
                title="Sign out"
                className="p-1.5 text-slate-400 hover:text-red-600 rounded-md hover:bg-red-50 transition-colors"
              >
                <LogOut className="w-4 h-4" />
              </button>
            </div>
          </div>
        </div>

        {/* Mobile Navigation */}
        <div className="md:hidden border-t border-slate-200 px-2 py-1.5 flex overflow-x-auto gap-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => {
                  if (item.id === 'quiz') setQuizTopicId(null);
                  setActiveTab(item.id);
                }}
                className={`flex items-center gap-1.5 px-2.5 py-1.5 rounded-md text-xs font-medium whitespace-nowrap ${
                  active ? 'bg-blue-50 text-blue-800' : 'text-slate-600'
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {activeTab === 'upload' && (
          <Upload onNavigate={(tab) => setActiveTab(tab)} />
        )}
        {activeTab === 'quiz' && (
          <Quiz
            preselectedTopicId={quizTopicId}
            onNavigate={(tab) => setActiveTab(tab)}
          />
        )}
        {activeTab === 'gap-report' && (
          <GapReport
            onRetakeTopic={handleRetakeTopic}
            onExplainTopic={handleExplainTopic}
            onNavigate={(tab) => setActiveTab(tab)}
          />
        )}
        {activeTab === 'revision-plan' && (
          <RevisionPlan onExplainTopic={handleExplainTopic} />
        )}
        {activeTab === 'dashboard' && <Dashboard />}
      </main>

      <TopicChat
        isOpen={chatOpen}
        onClose={() => setChatOpen(false)}
        initialTopic={chatTopic}
      />
    </div>
  );
}
