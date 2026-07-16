/*
  Applies the person's saved theme mode (dark/light/auto) and accent color
  as early as possible, before the page paints, to avoid a flash of the
  wrong theme. Include this <script> tag before any visible content.

  Exposes window.NairaTheme so Settings can read/change the choice later.
*/
(function () {
  var MODE_KEY = 'naira-coach-theme-mode';
  var ACCENT_KEY = 'naira-coach-accent';

  var PRESETS = {
    gold:   { name: 'Gold',   accent: '#E8A33D', contrast: '#171208' },
    teal:   { name: 'Teal',   accent: '#2FBF83', contrast: '#062013' },
    blue:   { name: 'Blue',   accent: '#4C8DFF', contrast: '#08142B' },
    purple: { name: 'Purple', accent: '#A66BFF', contrast: '#1B0B33' },
    coral:  { name: 'Coral',  accent: '#FF6B5B', contrast: '#2B0906' },
    pink:   { name: 'Pink',   accent: '#FF6FA5', contrast: '#2B0A17' },
  };

  function resolveMode(mode) {
    if (mode === 'auto') {
      var prefersLight = window.matchMedia && window.matchMedia('(prefers-color-scheme: light)').matches;
      return prefersLight ? 'light' : 'dark';
    }
    return mode === 'light' ? 'light' : 'dark';
  }

  function applyMode(mode, persist) {
    if (persist !== false) {
      try { localStorage.setItem(MODE_KEY, mode); } catch (e) {}
    }
    document.documentElement.setAttribute('data-theme', resolveMode(mode));
  }

  function applyAccent(id, persist) {
    var preset = PRESETS[id] || PRESETS.gold;
    if (persist !== false) {
      try { localStorage.setItem(ACCENT_KEY, id); } catch (e) {}
    }
    document.documentElement.style.setProperty('--accent', preset.accent);
    document.documentElement.style.setProperty('--accent-contrast', preset.contrast);
  }

  var savedMode, savedAccent;
  try {
    savedMode = localStorage.getItem(MODE_KEY) || 'dark';
    savedAccent = localStorage.getItem(ACCENT_KEY) || 'gold';
  } catch (e) {
    savedMode = 'dark';
    savedAccent = 'gold';
  }

  applyMode(savedMode, false);
  applyAccent(savedAccent, false);

  // Keep "auto" mode in sync if the OS theme changes while the tab is open.
  if (window.matchMedia) {
    var mq = window.matchMedia('(prefers-color-scheme: light)');
    var onChange = function () {
      var current;
      try { current = localStorage.getItem(MODE_KEY) || 'dark'; } catch (e) { current = 'dark'; }
      if (current === 'auto') applyMode('auto', false);
    };
    if (mq.addEventListener) mq.addEventListener('change', onChange);
    else if (mq.addListener) mq.addListener(onChange); // older Safari
  }

  window.NairaTheme = {
    PRESETS: PRESETS,
    getMode: function () { try { return localStorage.getItem(MODE_KEY) || 'dark'; } catch (e) { return 'dark'; } },
    getAccent: function () { try { return localStorage.getItem(ACCENT_KEY) || 'gold'; } catch (e) { return 'gold'; } },
    setMode: applyMode,
    setAccent: applyAccent,
  };
})();
