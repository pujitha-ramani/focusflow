/* ─── FocusFlow – shared utilities ─────────────────────────────────────────── */

// ── i18n ──────────────────────────────────────────────────────────────────────
const TRANSLATIONS = {
  en: {
    appName:         'FocusFlow',
    tagline:         'Master your focus, own your time.',
    login:           'Sign In',
    register:        'Create Account',
    dashboard:       'Dashboard',
    startSession:    'Start Session',
    endSession:      'End Session',
    distractions:    'Distractions',
    focusScore:      'Focus Score',
    studyTime:       'Study Time',
    analytics:       'Analytics',
    streak:          'Day Streak',
    sessions:        'Sessions',
    totalTime:       'Total Study Time',
    avgFocus:        'Avg Focus',
    stayFocused:     '🎯 Stay focused! You switched tabs.',
    sessionSaved:    'Session saved successfully!',
    motivational: {
      excellent: '🔥 Outstanding focus! You\'re in the zone!',
      good:      '✨ Great session! Keep building that momentum.',
      average:   '💪 Solid effort. Push a bit harder next time!',
      poor:      '🌱 Every session counts. You\'ll get there!'
    }
  },
  te: {
    appName:         'ఫోకస్‌ఫ్లో',
    tagline:         'మీ దృష్టిని మాస్టర్ చేయండి.',
    login:           'లాగిన్',
    register:        'ఖాతా తెరవండి',
    dashboard:       'డాష్‌బోర్డ్',
    startSession:    'సెషన్ ప్రారంభించు',
    endSession:      'సెషన్ ముగించు',
    distractions:    'దృష్టి మళ్లింపులు',
    focusScore:      'ఫోకస్ స్కోర్',
    studyTime:       'చదువు సమయం',
    analytics:       'విశ్లేషణలు',
    streak:          'రోజుల స్ట్రీక్',
    sessions:        'సెషన్లు',
    totalTime:       'మొత్తం చదువు సమయం',
    avgFocus:        'సగటు ఫోకస్',
    stayFocused:     '🎯 దృష్టి పెట్టండి! మీరు ట్యాబ్ మార్చారు.',
    sessionSaved:    'సెషన్ సేవ్ అయింది!',
    motivational: {
      excellent: '🔥 అద్భుతమైన ఫోకస్! మీరు గొప్పగా చేస్తున్నారు!',
      good:      '✨ చాలా బాగా చేశారు! ముందుకు సాగండి.',
      average:   '💪 మంచి ప్రయత్నం. మరింత కష్టపడండి!',
      poor:      '🌱 ప్రతి సెషన్ లెక్కింపుతుంది. మీరు చేయగలరు!'
    }
  }
};

let currentLang = localStorage.getItem('ff_lang') || 'en';

function t(key) {
  const keys = key.split('.');
  let obj = TRANSLATIONS[currentLang] || TRANSLATIONS.en;
  for (const k of keys) obj = obj?.[k];
  return obj || key;
}

function setLanguage(lang) {
  currentLang = lang;
  localStorage.setItem('ff_lang', lang);
  applyTranslations();
}

function applyTranslations() {
  document.querySelectorAll('[data-i18n]').forEach(el => {
    const key = el.getAttribute('data-i18n');
    el.textContent = t(key);
  });
  document.querySelectorAll('[data-i18n-placeholder]').forEach(el => {
    el.placeholder = t(el.getAttribute('data-i18n-placeholder'));
  });
}

// ── Theme ─────────────────────────────────────────────────────────────────────
function initTheme() {
  const saved = localStorage.getItem('ff_theme') || 'dark';
  setTheme(saved);
}

function setTheme(theme) {
  localStorage.setItem('ff_theme', theme);
  document.documentElement.setAttribute('data-theme', theme);
  const icon = document.getElementById('themeIcon');
  if (icon) icon.textContent = theme === 'dark' ? '☀️' : '🌙';
}

function toggleTheme() {
  const current = localStorage.getItem('ff_theme') || 'dark';
  setTheme(current === 'dark' ? 'light' : 'dark');
}

// ── API ───────────────────────────────────────────────────────────────────────
async function api(method, path, body = null) {
  const opts = {
    method,
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' }
  };
  if (body) opts.body = JSON.stringify(body);
  const res = await fetch(path, opts);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || 'Request failed');
  return data;
}

// ── Auth guard ────────────────────────────────────────────────────────────────
async function requireAuth() {
  try {
    const user = await api('GET', '/api/me');
    return user;
  } catch {
    window.location.href = '/';
    return null;
  }
}

// ── Format helpers ────────────────────────────────────────────────────────────
function formatTime(seconds) {
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  const s = seconds % 60;
  if (h > 0) return `${h}h ${m}m ${s}s`;
  if (m > 0) return `${m}m ${s}s`;
  return `${s}s`;
}

function formatTimePad(seconds) {
  const h = Math.floor(seconds / 3600).toString().padStart(2, '0');
  const m = Math.floor((seconds % 3600) / 60).toString().padStart(2, '0');
  const s = (seconds % 60).toString().padStart(2, '0');
  return `${h}:${m}:${s}`;
}

// ── Sound alert ───────────────────────────────────────────────────────────────
function playDistractSound() {
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.frequency.setValueAtTime(880, ctx.currentTime);
    osc.frequency.setValueAtTime(660, ctx.currentTime + 0.1);
    gain.gain.setValueAtTime(0.3, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.4);
    osc.start(ctx.currentTime);
    osc.stop(ctx.currentTime + 0.4);
  } catch (e) { /* Audio not available */ }
}

// ── Notification ──────────────────────────────────────────────────────────────
function showToast(msg, type = 'info') {
  const container = document.getElementById('toastContainer') || createToastContainer();
  const toast = document.createElement('div');
  toast.className = `toast toast-${type}`;
  toast.textContent = msg;
  container.appendChild(toast);
  requestAnimationFrame(() => toast.classList.add('show'));
  setTimeout(() => {
    toast.classList.remove('show');
    setTimeout(() => toast.remove(), 400);
  }, 3500);
}

function createToastContainer() {
  const el = document.createElement('div');
  el.id = 'toastContainer';
  el.className = 'toast-container';
  document.body.appendChild(el);
  return el;
}

// ── PDF Export ────────────────────────────────────────────────────────────────
async function exportReport() {
  try {
    const [sessions, analytics] = await Promise.all([
      api('GET', '/api/sessions?limit=50'),
      api('GET', '/api/analytics')
    ]);

    const lines = [
      'FOCUSFLOW – STUDY REPORT',
      '========================',
      `Generated: ${new Date().toLocaleString()}`,
      '',
      'SUMMARY',
      `Total Sessions : ${analytics.total_sessions}`,
      `Total Study Time: ${formatTime(analytics.total_time)}`,
      `Average Focus   : ${analytics.avg_focus}%`,
      `Current Streak  : ${analytics.streak} days`,
      '',
      'SESSION HISTORY',
      '─'.repeat(60),
      'Date       | Study Time | Distractions | Focus Score',
      '─'.repeat(60),
      ...sessions.map(s =>
        `${s.date} | ${formatTime(s.study_time).padEnd(10)} | ${String(s.distractions).padEnd(12)} | ${s.focus_score}%`
      )
    ];

    const blob = new Blob([lines.join('\n')], { type: 'text/plain' });
    const url  = URL.createObjectURL(blob);
    const a    = document.createElement('a');
    a.href     = url;
    a.download = `focusflow-report-${new Date().toISOString().split('T')[0]}.txt`;
    a.click();
    URL.revokeObjectURL(url);
    showToast('Report exported!', 'success');
  } catch (e) {
    showToast('Export failed: ' + e.message, 'error');
  }
}

// Init on load
document.addEventListener('DOMContentLoaded', () => {
  initTheme();
  applyTranslations();
});
