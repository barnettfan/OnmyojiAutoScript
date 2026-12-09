'use strict';

(() => {
  const API = '/tool/asset-cache/api/snapshots';
  const PALETTE = ['#e8bb62','#75b9c8','#cf7b85','#9ac677','#b897d6','#e58d57','#70c4a1','#d89ab7','#83a6e8','#d4c56c','#c68568','#a6b9a1'];
  const METRICS = {
    jade: {label: '勾玉', unit: '枚'},
    coin: {label: '金币', unit: '枚'},
    actionPoint: {label: '体力', unit: '点'},
    sixStarLevel15Souls: {label: '六星 +15 御魂', unit: '个'},
  };
  const SVG_NS = 'http://www.w3.org/2000/svg';
  const state = {configs: [], snapshotCount: 0, notifications: [], hidden: new Map()};
  let rerenderTimer;

  const $ = selector => document.querySelector(selector);
  const svg = (tag, attributes = {}) => {
    const node = document.createElementNS(SVG_NS, tag);
    Object.entries(attributes).forEach(([key, value]) => node.setAttribute(key, String(value)));
    return node;
  };
  const colorFor = index => PALETTE[index] || `hsl(${(index * 47) % 360} 62% 66%)`;

  function formatNumber(value) {
    return new Intl.NumberFormat('zh-CN').format(value);
  }

  function formatAxisNumber(value) {
    const absolute = Math.abs(value);
    if (absolute >= 100000000) return `${(value / 100000000).toFixed(1)} 亿`;
    if (absolute >= 10000) return `${(value / 10000).toFixed(1)} 万`;
    return formatNumber(Math.round(value));
  }

  function parseTime(value) {
    const time = Date.parse(value);
    return Number.isFinite(time) ? time : 0;
  }

  function formatTime(value, short = false) {
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return value;
    const options = short
      ? {month: '2-digit', day: '2-digit'}
      : {year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit'};
    return new Intl.DateTimeFormat('zh-CN', options).format(date).replaceAll('/', '-');
  }

  function showTooltip(event, configName, sample, metric) {
    const tooltip = $('#tooltip');
    tooltip.replaceChildren();
    const title = document.createElement('strong');
    title.textContent = configName;
    tooltip.append(title, document.createElement('br'), document.createTextNode(
      `${formatTime(sample.capturedAt)}\n${METRICS[metric].label}：${formatNumber(sample[metric])} ${METRICS[metric].unit}`,
    ));
    tooltip.hidden = false;
    moveTooltip(event);
  }

  function moveTooltip(event) {
    const tooltip = $('#tooltip');
    const margin = 14;
    const left = Math.min(event.clientX + margin, window.innerWidth - tooltip.offsetWidth - margin);
    const top = Math.min(event.clientY + margin, window.innerHeight - tooltip.offsetHeight - margin);
    tooltip.style.left = `${Math.max(margin, left)}px`;
    tooltip.style.top = `${Math.max(margin, top)}px`;
  }

  function hideTooltip() {
    $('#tooltip').hidden = true;
  }

  function notificationText(notification) {
    const changed = notification.changes.filter(change => change.delta !== 0);
    const details = changed.length
      ? changed.map(change => `${change.delta > 0 ? '增加' : '减少'} ${formatNumber(Math.abs(change.delta))} ${change.label}`).join('、')
      : '各项财产均无变化';
    return `${notification.accountName} 账号${notification.label}：${details}`;
  }

  function comparisonName(kind) {
    return {yesterday: '昨天与今天', monthStart: '本月一号与今天', lastCache: '上次与本次'}[kind] || '财产比较';
  }

  function setFeedOpen(open) {
    const feed = $('.change-feed');
    const toggle = $('#feed-toggle');
    feed.classList.toggle('is-open', open);
    toggle.setAttribute('aria-expanded', String(open));
    $('#feed-panel').hidden = !open;
  }

  function renderFeed() {
    const track = $('#feed-track');
    const messages = $('#feed-messages');
    const notifications = state.notifications;
    $('#feed-count').textContent = notifications.length ? `查看全部 ${notifications.length} 条` : '暂无变动';
    track.replaceChildren();
    messages.replaceChildren();
    if (!notifications.length) {
      track.textContent = '暂时没有可比较的财产缓存记录';
      messages.append(Object.assign(document.createElement('p'), {
        className: 'feed-empty', textContent: '账号至少需要两次缓存记录，或同时存在昨天与今天 / 本月一号与今天的记录后，才会在这里显示变动。',
      }));
      return;
    }

    const tickerText = notifications.map(notificationText).join('　　◆　　');
    for (let copy = 0; copy < 2; copy += 1) {
      const item = document.createElement('span');
      item.className = 'feed-track-copy';
      item.textContent = `${tickerText}　　◆　　`;
      track.append(item);
    }

    notifications.forEach(notification => {
      const article = document.createElement('article');
      article.className = 'feed-message';
      const heading = document.createElement('div');
      heading.className = 'feed-message-heading';
      const account = document.createElement('strong');
      account.textContent = `${notification.accountName} 账号`;
      const comparison = document.createElement('span');
      comparison.className = 'comparison-badge';
      comparison.textContent = comparisonName(notification.kind);
      heading.append(account, comparison);
      const detail = document.createElement('p');
      detail.textContent = notificationText(notification);
      const timestamp = document.createElement('time');
      timestamp.textContent = `${formatTime(notification.beforeCapturedAt)} → ${formatTime(notification.currentCapturedAt)}`;
      article.append(heading, detail, timestamp);
      messages.append(article);
    });
  }

  function domain(values, minimumSpan = 1) {
    let min = Math.min(...values);
    let max = Math.max(...values);
    const span = max - min;
    const padding = Math.max(span * 0.12, Math.abs(max || min) * 0.035, minimumSpan);
    if (!span) {
      min -= padding;
      max += padding;
    } else {
      min -= padding;
      max += padding;
    }
    return [min, max];
  }

  function timeDomain(configs) {
    const times = configs.flatMap(config => config.samples.map(sample => parseTime(sample.capturedAt))).filter(Boolean);
    if (!times.length) return [0, 1];
    const min = Math.min(...times);
    const max = Math.max(...times);
    return min === max ? [min - 43200000, max + 43200000] : [min, max];
  }

  function hiddenFor(metric) {
    if (!state.hidden.has(metric)) state.hidden.set(metric, new Set());
    return state.hidden.get(metric);
  }

  function createLegend(card, metric) {
    const legend = card.querySelector('.legend');
    legend.replaceChildren();
    const hidden = hiddenFor(metric);
    state.configs.forEach((config, index) => {
      const button = document.createElement('button');
      const isHidden = hidden.has(config.configName);
      button.type = 'button';
      button.className = `legend-button${isHidden ? ' is-hidden' : ''}`;
      button.setAttribute('aria-pressed', String(!isHidden));
      button.title = isHidden ? `显示 ${config.configName}` : `隐藏 ${config.configName}`;
      const swatch = document.createElement('span');
      swatch.className = 'legend-swatch';
      swatch.style.background = colorFor(index);
      button.append(swatch, document.createTextNode(config.configName));
      button.addEventListener('click', () => {
        if (hidden.has(config.configName)) hidden.delete(config.configName);
        else hidden.add(config.configName);
        renderCard(card);
      });
      legend.append(button);
    });
  }

  function appendText(parent, text, attributes) {
    const node = svg('text', attributes);
    node.textContent = text;
    parent.append(node);
    return node;
  }

  function renderCard(card) {
    const metric = card.dataset.metric;
    const chart = card.querySelector('.chart');
    createLegend(card, metric);
    chart.replaceChildren();
    const allConfigs = state.configs.filter(config => config.samples.length);
    const visibleConfigs = allConfigs.filter(config => !hiddenFor(metric).has(config.configName));
    if (!allConfigs.length) {
      chart.append(Object.assign(document.createElement('div'), {className: 'empty-chart', textContent: '尚无财产缓存记录'}));
      return;
    }
    if (!visibleConfigs.length) {
      chart.append(Object.assign(document.createElement('div'), {className: 'empty-chart', textContent: '所有配置已隐藏；点击图例恢复显示'}));
      return;
    }

    const width = Math.max(560, Math.round(chart.clientWidth || 560));
    const height = Math.max(260, Math.round(chart.clientHeight || 290));
    const pad = {top: 16, right: 20, bottom: 42, left: 64};
    const plotWidth = width - pad.left - pad.right;
    const plotHeight = height - pad.top - pad.bottom;
    const [timeMin, timeMax] = timeDomain(allConfigs);
    const metricValues = visibleConfigs.flatMap(config => config.samples.map(sample => Number(sample[metric]))).filter(Number.isFinite);
    const [valueMin, valueMax] = domain(metricValues);
    const xAt = time => pad.left + ((time - timeMin) / (timeMax - timeMin)) * plotWidth;
    const yAt = value => pad.top + (1 - (value - valueMin) / (valueMax - valueMin)) * plotHeight;
    const graph = svg('svg', {viewBox: `0 0 ${width} ${height}`, preserveAspectRatio: 'none', 'aria-hidden': 'true'});
    const grid = svg('g');
    graph.append(grid);

    for (let tick = 0; tick <= 4; tick += 1) {
      const y = pad.top + (tick / 4) * plotHeight;
      const value = valueMax - ((valueMax - valueMin) * tick) / 4;
      grid.append(svg('line', {x1: pad.left, x2: width - pad.right, y1: y, y2: y, class: 'grid-line'}));
      appendText(grid, formatAxisNumber(value), {x: pad.left - 9, y: y + 4, class: 'axis-label', 'text-anchor': 'end'});
    }
    for (let tick = 0; tick <= 3; tick += 1) {
      const time = timeMin + ((timeMax - timeMin) * tick) / 3;
      const x = xAt(time);
      grid.append(svg('line', {x1: x, x2: x, y1: pad.top, y2: height - pad.bottom, class: 'grid-line', opacity: '.45'}));
      appendText(grid, formatTime(time, true), {x, y: height - 15, class: 'axis-label', 'text-anchor': 'middle'});
    }
    visibleConfigs.forEach(config => {
      const index = state.configs.findIndex(item => item.configName === config.configName);
      const color = colorFor(index);
      const points = config.samples
        .filter(sample => Number.isFinite(Number(sample[metric])) && parseTime(sample.capturedAt))
        .map(sample => ({sample, x: xAt(parseTime(sample.capturedAt)), y: yAt(Number(sample[metric]))}));
      if (!points.length) return;
      const line = svg('polyline', {points: points.map(point => `${point.x},${point.y}`).join(' '), stroke: color, class: 'series-line'});
      graph.append(line);
      points.forEach(point => {
        const dot = svg('circle', {cx: point.x, cy: point.y, r: 4, fill: color, class: 'series-point', tabindex: 0});
        const title = svg('title');
        title.textContent = `${config.configName}\n${formatTime(point.sample.capturedAt)}\n${METRICS[metric].label}：${formatNumber(point.sample[metric])} ${METRICS[metric].unit}`;
        dot.append(title);
        dot.addEventListener('mouseenter', event => showTooltip(event, config.configName, point.sample, metric));
        dot.addEventListener('mousemove', moveTooltip);
        dot.addEventListener('mouseleave', hideTooltip);
        dot.addEventListener('focus', event => showTooltip(event, config.configName, point.sample, metric));
        dot.addEventListener('blur', hideTooltip);
        graph.append(dot);
      });
    });
    chart.append(graph);
  }

  function renderAll() {
    document.querySelectorAll('.chart-card').forEach(renderCard);
  }

  function updateHeader(generatedAt) {
    const accountCount = state.configs.length;
    $('#summary').textContent = `${accountCount} 个账号 · ${formatNumber(state.snapshotCount)} 条快照`;
  }

  async function load() {
    const refresh = $('#refresh');
    refresh.disabled = true;
    refresh.textContent = '读取中…';
    try {
      const response = await fetch(API, {cache: 'no-store'});
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || '读取缓存失败');
      state.configs = Array.isArray(payload.configs) ? payload.configs : [];
      state.snapshotCount = Number(payload.snapshotCount) || 0;
      state.notifications = Array.isArray(payload.notifications) ? payload.notifications : [];
      updateHeader(payload.generatedAt);
      renderFeed();
      renderAll();
    } catch (error) {
      $('#summary').textContent = '读取失败';
      state.notifications = [];
      $('#feed-track').textContent = error.message || '无法读取财产缓存';
      $('#feed-count').textContent = '读取失败';
      $('#feed-messages').replaceChildren(Object.assign(document.createElement('p'), {
        className: 'feed-empty chart-error', textContent: error.message || '无法读取财产缓存，请稍后刷新。',
      }));
      document.querySelectorAll('.chart').forEach(chart => {
        chart.replaceChildren(Object.assign(document.createElement('div'), {className: 'empty-chart chart-error', textContent: '无法读取财产缓存，请稍后刷新'}));
      });
    } finally {
      refresh.disabled = false;
      refresh.textContent = '刷新数据';
    }
  }

  $('#refresh').addEventListener('click', load);
  $('#feed-toggle').addEventListener('click', () => setFeedOpen(!$('.change-feed').classList.contains('is-open')));
  $('#feed-close').addEventListener('click', () => setFeedOpen(false));
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape') setFeedOpen(false);
  });
  window.addEventListener('resize', () => {
    clearTimeout(rerenderTimer);
    rerenderTimer = setTimeout(renderAll, 120);
  });
  load();
})();
