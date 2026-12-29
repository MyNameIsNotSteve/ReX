const HASHTAG_KEY = 'rex_hashtag';
const TRUNCATE_LENGTH = 280;

function loadHashtag() {
  const input = document.getElementById('hashtag');
  const saved = localStorage.getItem(HASHTAG_KEY);
  input.value = saved !== null ? saved : '#oldtweets';
}

function saveHashtag() {
  const input = document.getElementById('hashtag');
  localStorage.setItem(HASHTAG_KEY, input.value);
}

function getHashtag() {
  const input = document.getElementById('hashtag');
  let tag = (input.value || '').trim();
  if (tag && !tag.startsWith('#')) tag = '#' + tag;
  return tag;
}

// Navigation
function showView(name) {
  document.getElementById('timeline-view').style.display = name === 'timeline' ? '' : 'none';
  document.getElementById('import-view').style.display = name === 'import' ? '' : 'none';
  document.getElementById('view-title').textContent = name === 'import' ? 'Import' : 'Timeline';
  document.querySelectorAll('.nav-link').forEach(a => {
    a.classList.toggle('active', a.dataset.view === name);
  });
  if (name === 'timeline') loadTweets();
}

document.querySelectorAll('.nav-link').forEach(a => {
  a.addEventListener('click', e => {
    e.preventDefault();
    showView(a.dataset.view);
  });
});

// Import
const dropZone = document.getElementById('drop-zone');
const fileInput = document.getElementById('file-input');
const browseBtn = document.getElementById('browse-btn');
const importProgress = document.getElementById('import-progress');
const importStatus = document.getElementById('import-status');
const importLog = document.getElementById('import-log');
const importNote = document.getElementById('import-note');

browseBtn.addEventListener('click', e => {
  e.stopPropagation();
  fileInput.click();
});
dropZone.addEventListener('click', () => fileInput.click());

dropZone.addEventListener('dragover', e => {
  e.preventDefault();
  dropZone.classList.add('dragover');
});
dropZone.addEventListener('dragleave', () => dropZone.classList.remove('dragover'));
dropZone.addEventListener('drop', e => {
  e.preventDefault();
  dropZone.classList.remove('dragover');
  if (e.dataTransfer.files.length) uploadFile(e.dataTransfer.files[0]);
});
fileInput.addEventListener('change', () => {
  if (fileInput.files.length) uploadFile(fileInput.files[0]);
});

async function uploadFile(file) {
  if (!file.name.toLowerCase().endsWith('.zip')) {
    alert('Please select a .zip file');
    return;
  }
  importProgress.style.display = '';
  importStatus.textContent = `Importing ${file.name}…`;
  importLog.textContent = '';
  importNote.style.display = 'none';

  const form = new FormData();
  form.append('file', file);

  try {
    const res = await fetch('/import', { method: 'POST', body: form });
    const data = await res.json();
    if (res.ok && data.status === 'success') {
      importStatus.textContent = data.summary;
      importLog.textContent = data.log || data.summary;
      importNote.style.display = '';
      loadTweets();
    } else {
      importStatus.textContent = 'Import failed';
      importLog.textContent = data.message || 'Unknown error';
    }
  } catch (err) {
    importStatus.textContent = 'Error';
    importLog.textContent = err.message;
  } finally {
    importProgress.style.display = 'none';
    fileInput.value = '';
  }
}

async function loadTweets() {
  const timeline = document.getElementById('timeline');
  const status = document.getElementById('status');
  status.textContent = 'Loading archive…';

  try {
    const res = await fetch('/tweets');
    if (!res.ok) throw new Error('Failed to load tweets');
    const data = await res.json();

    timeline.innerHTML = '';
    if (!data || data.length === 0) {
      status.textContent = 'No tweets found. Import an archive first.';
      return;
    }

    status.textContent = '';
    data.forEach(thread => renderThread(thread, timeline));
  } catch (err) {
    status.textContent = 'Error loading tweets: ' + err.message;
    console.error(err);
  }
}

function renderThread(thread, container) {
  const isThread = thread.length > 1;
  const wrapper = document.createElement('div');
  wrapper.className = isThread ? 'thread' : '';

  thread.forEach((tweet, idx) => {
    const el = document.createElement('div');
    el.className = 'tweet';
    el.innerHTML = renderTweetHTML(tweet);

    const expandBtn = el.querySelector('.expand-btn');
    if (expandBtn) {
      expandBtn.onclick = () => {
        const textEl = el.querySelector('.text');
        const isExpanded = textEl.dataset.expanded === 'true';
        if (isExpanded) {
          textEl.textContent = textEl.dataset.short;
          expandBtn.textContent = 'Show more';
          textEl.dataset.expanded = 'false';
        } else {
          textEl.textContent = textEl.dataset.full;
          expandBtn.textContent = 'Show less';
          textEl.dataset.expanded = 'true';
        }
      };
    }

    const actions = el.querySelector('.actions');

    const btn = document.createElement('button');
    btn.textContent = '↻ Repost';
    btn.onclick = () => repost([tweet], btn);
    actions.appendChild(btn);

    if (isThread && idx === 0) {
      const threadBtn = document.createElement('button');
      threadBtn.textContent = '↻ Repost thread';
      threadBtn.onclick = () => repost(thread, threadBtn);
      actions.appendChild(threadBtn);
    }

    wrapper.appendChild(el);
  });

  container.appendChild(wrapper);
}

function renderTweetHTML(tweet) {
  const date = new Date(tweet.created_at).toLocaleString(undefined, {
    month: 'short', day: 'numeric', year: 'numeric', hour: 'numeric', minute: '2-digit'
  });

  const user = tweet.user || {};
  const name = user.name || 'Archive';
  const handle = user.screen_name || 'archive';
  const initial = (name[0] || 'A').toUpperCase();
  const avatarHTML = user.avatar
    ? `<img class="avatar" src="/avatar" alt="">`
    : `<div class="avatar">${initial}</div>`;

  const fullText = tweet.text || '';
  const isLong = fullText.length > TRUNCATE_LENGTH;
  const shortText = isLong ? fullText.slice(0, TRUNCATE_LENGTH).trim() + '…' : fullText;

  let mediaHTML = '';
  if (tweet.media && tweet.media.length) {
    mediaHTML = '<div class="media">' + tweet.media.map(m => {
      const src = `/media/${encodeURIComponent(m.filename)}`;
      if (m.type === 'video' || m.type === 'animated_gif') {
        return `<video controls src="${src}"></video>`;
      }
      return `<img src="${src}" alt="">`;
    }).join('') + '</div>';
  }

  const expandBtn = isLong ? `<button class="expand-btn">Show more</button>` : '';

  return `
    ${avatarHTML}
    <div class="tweet-body">
      <div class="tweet-header">
        <span class="name">${escapeHTML(name)}</span>
        <span class="handle">@${escapeHTML(handle)}</span>
        <span class="date">· ${date}</span>
      </div>
      <div class="text" data-full="${escapeHTML(fullText)}" data-short="${escapeHTML(shortText)}" data-expanded="false">${escapeHTML(shortText)}</div>
      ${expandBtn}
      ${mediaHTML}
      <div class="actions"></div>
    </div>
  `;
}

function escapeHTML(str) {
  return str
    .replace(/&/g, '&')
    .replace(/</g, '<')
    .replace(/>/g, '>')
    .replace(/"/g, '"')
    .replace(/'/g, '&#039;');
}

async function repost(thread, button) {
  button.disabled = true;
  const original = button.textContent;
  button.textContent = 'Posting…';

  const hashtag = getHashtag();

  try {
    const endpoint = thread.length > 1 ? '/rethread' : '/retweet';
    let payload;

    if (thread.length > 1) {
      payload = thread.map(t => ({
        text: hashtag ? (t.text || '') + ' ' + hashtag : (t.text || ''),
        media: t.media || []
      }));
    } else {
      const t = thread[0];
      const text = t.text || '';
      payload = {
        text: hashtag ? text + ' ' + hashtag : text,
        media: t.media || []
      };
    }

    const res = await fetch(endpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });

    const text = await res.text();
    let result;
    try {
      result = JSON.parse(text);
    } catch {
      result = { status: 'error', message: text || `HTTP ${res.status}` };
    }

    if (res.ok && result.status === 'success') {
      button.textContent = 'Posted!';
    } else {
      button.textContent = 'Failed';
      alert(result.message || `HTTP ${res.status}`);
      button.disabled = false;
      button.textContent = original;
    }
  } catch (err) {
    button.textContent = 'Error';
    alert(err.message);
    button.disabled = false;
    button.textContent = original;
  }
}

loadHashtag();
document.getElementById('hashtag').addEventListener('change', saveHashtag);
document.getElementById('hashtag').addEventListener('blur', saveHashtag);
loadTweets();
