const API_BASE = '/api';

export function getToken() {
  return localStorage.getItem('gapfinder_token');
}

export function setAuth(token, user) {
  localStorage.setItem('gapfinder_token', token);
  localStorage.setItem('gapfinder_user', JSON.stringify(user));
}

export function clearAuth() {
  localStorage.removeItem('gapfinder_token');
  localStorage.removeItem('gapfinder_user');
}

export function getStoredUser() {
  try {
    const raw = localStorage.getItem('gapfinder_user');
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

async function request(path, options = {}) {
  const token = getToken();
  const headers = { ...(options.headers || {}) };
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  if (!(options.body instanceof FormData) && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (res.status === 401) {
    clearAuth();
    window.dispatchEvent(new Event('gapfinder-auth-expired'));
  }

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Request failed (${res.status})`);
  }
  return data;
}

export const api = {
  login: (email, password) =>
    request('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),
  register: (name, email, password) =>
    request('/auth/register', {
      method: 'POST',
      body: JSON.stringify({ name, email, password }),
    }),
  me: () => request('/auth/me'),

  uploadDocument: (file, docType) => {
    const fd = new FormData();
    fd.append('file', file);
    fd.append('doc_type', docType);
    return request('/documents/upload', { method: 'POST', body: fd });
  },
  listDocuments: () => request('/documents'),
  deleteDocument: (id) => request(`/documents/${id}`, { method: 'DELETE' }),

  generateTopics: () => request('/topics/generate', { method: 'POST' }),
  getTopics: () => request('/topics'),

  generateQuiz: (topicIds = null, questionsPerTopic = 2) =>
    request('/quiz/generate', {
      method: 'POST',
      body: JSON.stringify({ topic_ids: topicIds, questions_per_topic: questionsPerTopic }),
    }),
  submitQuiz: (answers) =>
    request('/quiz/submit', {
      method: 'POST',
      body: JSON.stringify({ answers }),
    }),
  getQuizAttempts: () => request('/quiz/attempts'),

  getGapReport: () => request('/gap-report'),

  generateRevisionPlan: (daysAvailable, hoursPerDay) =>
    request('/revision-plan/generate', {
      method: 'POST',
      body: JSON.stringify({ days_available: daysAvailable, hours_per_day: hoursPerDay }),
    }),
  getLatestRevisionPlan: () => request('/revision-plan/latest'),

  explainTopic: (topicName, question) =>
    request('/chat/explain', {
      method: 'POST',
      body: JSON.stringify({ topic_name: topicName, question }),
    }),
  getRagArchitecture: () => request('/rag/architecture'),
};
