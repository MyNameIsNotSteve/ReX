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

function getHashtag() {
  const input = document.getElementById('hashtag');
  let tag = (input.value || '').trim();
  if (tag && !tag.startsWith('#')) tag = '#' + tag;
  return tag;
}

function renderThread(thread, container) {
  const isThread = thread.length > 1;
  const wrapper = document.createElement('div');
  wrapper.className = isThread ? 'thread' : 'tweet';

  thread.forEach((tweet, idx) => {
    const el = document.createElement('div');
    el.className = 'tweet-item';
    if (isThread && idx > 0) el.style.marginLeft = '16px';
    el.innerHTML = renderTweetHTML(tweet);
    wrapper.appendChild(el);
  });

  const actions = document.createElement('div');
  actions.className = 'actions';
  const btn = document.createElement('button');
  btn.textContent = isThread ? 'Repost thread' : 'Repost';
  btn.onclick = () => repost(thread, btn);
  actions.appendChild(btn);
  wrapper.appendChild(actions);

  container.appendChild(wrapper);
}

function renderTweetHTML(tweet) {
  const date = new Date(tweet.created_at).toLocaleString();
  let mediaHTML = '';
  if (tweet.media && tweet.media.length) {
    mediaHTML = '<div class="media">' + tweet.media.map(m => {
      const src = `/media/${encodeURIComponent(m.filename)}`;
      if (m.type === 'video' || m.type === 'animated_gif') {
        return `<video controls src="${src}"></video>`;
      }
      return `<img src="${src}" alt="media">`;
    }).join('') + '</div>';
  }

  return `
    <div class="tweet-header">
      <span class="date">${date}</span>
    </div>
    <div class="text">${escapeHTML(tweet.text || '')}</div>
    ${mediaHTML}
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
        text: hashtag ? (t.text || '') + ' ' + hashtag : (t.text || '')
      }));
    } else {
      const text = thread[0].text || '';
      payload = { text: hashtag ? text + ' ' + hashtag : text };
    }

    console.log('Posting to', endpoint, payload);

    const res = await fetch(endpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });

    const text = await res.text();
    console.log('Response status:', res.status, 'body:', text);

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
    console.error(err);
  }
}

loadTweets();
