'use strict';

// The public FFprobe index gives sample positions in the two known files.
// Never parse, play, inject or transmit data provided by the visitor.
const byId = id => document.getElementById(id);
const pick = byId('pick'), input = byId('input'), stop = byId('stop'), drop = byId('drop');
const statusText = byId('status'), results = byId('results');
const count = n => n.toLocaleString('en-US');
const frameId = i => String(i).padStart(5, '0');
const pair = ['4k', 'silent'];
const labels = new Map(Object.entries(movieChecks.files).map(([key, f]) => [f.size, key]));
let busy = false;
let cancelled = false;

function element(parent, tag, text, cls) {
  const el = document.createElement(tag);
  if (cls) el.className = cls;
  if (text) el.textContent = text;
  parent.append(el);
  return el;
}

function row(name) {
  const part = element(results, 'article');
  part.dataset.state = 'reading';
  const header = element(part, 'div', null, 'progress');
  element(header, 'h3', name);
  const amount = element(header, 'output', '0%');
  const bar = element(part, 'progress');
  bar.setAttribute('aria-label', name);
  bar.max = 1;
  bar.value = 0;
  const line = element(part, 'p', 'Reading…', 'line');
  const description = element(part, 'p');
  return {
    progress(fraction, detail) {
      amount.textContent = Math.floor(fraction * 100) + '%';
      bar.value = fraction;
      line.textContent = detail;
    },
    finish(state, label, message, details = '') {
      part.dataset.state = state;
      amount.textContent = label;
      if (state === 'match') bar.value = 1;
      line.textContent = message;
      description.textContent = details;
    }
  };
}

async function hash(data) {
  const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', data));
  return Array.from(digest, b => b.toString(16).padStart(2, '0')).join('');
}

function same(a, b) {
  if (a.length !== b.length) return false;
  for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return false;
  return true;
}

function differences(indices) {
  return indices.length ? ' The first difference in display order is frame ' + frameId(Math.min(...indices)) + '.' : '';
}

async function readSection(entry, section) {
  const {file, spec, key} = entry;
  const [end, last, expected] = spec.blocks[section];
  const [begin, first] = spec.blocks[section - 1] || [0, 0];
  const data = new Uint8Array(await file.slice(begin, end).arrayBuffer());
  if (data.length !== end - begin) throw new Error('The file changed while it was open.');
  const whole = hash(data);
  const views = [];
  const hashes = [];
  const column = pair.indexOf(key) + 1;
  for (let i = first; i < last; i++) {
    const sample = movieChecks.pictures[i];
    const start = sample[column] - begin;
    if (start < 0 || start + sample[3] > data.length) throw new Error('Invalid sample boundaries.');
    const view = data.subarray(start, start + sample[3]);
    views.push(view);
    hashes.push(hash(view));
  }
  const actual = await Promise.all(hashes);
  for (let i = 0; i < actual.length; i++) {
    const sample = movieChecks.pictures[first + i];
    if (actual[i] !== sample[4]) entry.badPictures.push(sample[0]);
  }
  if (await whole !== expected) entry.badSections.push(section);
  entry.ui.progress(end / spec.size, last
    ? count(last - entry.badPictures.length) + ' matching pictures out of ' + count(last) + ' checked'
    : count(end) + ' of ' + count(spec.size) + ' bytes checked');
  return {views, first, last};
}

async function scan(entries) {
  const compare = entries.length === 2 ? row('Direct 4K comparison') : null;
  const different = [];
  const total = movieChecks.pictures.length;
  let checked = 0;
  for (const entry of entries) {
    entry.ui = row(entry.spec.label);
    entry.badSections = [];
    entry.badPictures = [];
  }
  try {
    const sections = entries[0].spec.blocks.length;
    for (let i = 0; i < sections; i++) {
      if (cancelled) throw new Error('Stopped before completion.');
      const [a, b] = await Promise.all(entries.map(entry => readSection(entry, i)));
      if (compare) {
        if (a.first !== checked || b.first !== checked || a.last !== b.last) throw new Error('Wrong picture order.');
        for (let j = 0; j < a.views.length; j++) {
          if (!same(a.views[j], b.views[j])) different.push(movieChecks.pictures[checked][0]);
          checked++;
        }
        compare.progress(checked / total, count(checked) + ' of ' + count(total) + ' pictures compared');
      }
    }
    if (compare) {
      if (checked !== total) throw new Error('Incomplete picture comparison.');
      compare.finish(different.length ? 'error' : 'match', count(checked - different.length) + ' / ' + count(total),
        different.length ? (different.length === 1 ? 'One coded picture differs.' :
          count(different.length) + ' coded pictures differ.') + differences(different)
          : 'Every H.264 picture matches byte for byte.',
        'Only the picture data at the recorded offsets was compared. See the file checks below for audio and metadata.');
    }
    for (const entry of entries) {
      const {key, spec, badSections, badPictures, ui} = entry;
      const changed = badSections.length || badPictures.length;
      const pictureDetail = pair.includes(key)
        ? count(total - badPictures.length) + ' of ' + count(total) +
          ' picture hashes match the isolated render.' + differences(badPictures)
        : 'This edition has its own encode. No picture comparison with the 4K master was performed.';
      ui.finish(changed ? 'error' : 'match', changed ? 'Different' : 'Verified',
        changed ? (badSections.length === 1 ? 'One file section differs from the recorded copy.' :
          count(badSections.length) + ' file sections differ from the recorded copy.')
          : 'All ' + count(spec.size) + ' bytes checked in ' + count(spec.blocks.length) + ' sections. Every section matches.',
        pictureDetail);
    }
    return !different.length && entries.every(e => !e.badSections.length && !e.badPictures.length);
  } catch (error) {
    const message = cancelled ? 'You stopped the check.' : 'Could not read this selection. ' + error.message;
    for (const ui of [compare, ...entries.map(entry => entry.ui)]) {
      if (ui) ui.finish('error', 'Incomplete', message);
    }
    return false;
  }
}

async function check(files) {
  if (busy || !files.length) return;
  busy = true;
  cancelled = false;
  pick.hidden = true;
  stop.hidden = false;
  results.replaceChildren();
  statusText.textContent = 'Checking your selection on this device…';
  try {
    if (!globalThis.crypto?.subtle) throw new Error('Use a browser with SHA-256 support over HTTPS or open the offline page.');
    const pending = new Map();
    let ok = true;
    for (const file of files) {
      const key = labels.get(file.size);
      if (!key || pending.has(key)) {
        row(file.name).finish('error', 'Skipped', !key
          ? 'This size does not match any published MP4. Choose an original, complete download.'
          : 'Two files have the same expected size. Check the second file separately.');
        ok = false;
      } else {
        pending.set(key, {file, key, spec: movieChecks.files[key]});
      }
    }
    const jobs = [];
    if (pair.every(key => pending.has(key))) {
      jobs.push(pair.map(key => pending.get(key)));
      for (const key of pair) pending.delete(key);
    }
    for (const entry of pending.values()) jobs.push([entry]);
    for (const job of jobs) {
      if (cancelled) break;
      if (!(await scan(job))) ok = false;
    }
    statusText.textContent = cancelled ? 'Check stopped.' : ok ? 'All checks passed.' : 'Review the results below.';
  } catch (error) {
    statusText.textContent = 'Check incomplete. ' + error.message;
  } finally {
    pick.hidden = false;
    stop.hidden = true;
    busy = false;
  }
}

pick.addEventListener('click', () => input.click());
input.addEventListener('change', () => {
  const files = Array.from(input.files);
  input.value = '';
  check(files);
});
stop.addEventListener('click', () => { cancelled = true; });
for (const name of ['dragover', 'drop']) {
  document.addEventListener(name, event => event.preventDefault());
}
drop.addEventListener('dragover', () => { if (!busy) drop.setAttribute('data-drag', ''); });
drop.addEventListener('dragleave', () => drop.removeAttribute('data-drag'));
drop.addEventListener('drop', event => {
  drop.removeAttribute('data-drag');
  check(Array.from(event.dataTransfer.files));
});
