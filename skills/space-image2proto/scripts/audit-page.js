/* Run with page.evaluate(auditPage, options). This module never launches a browser. */
function auditPage(options = {}) {
  const rootSelector = options.rootSelector || '.screen';
  const root = document.querySelector(rootSelector);
  if (!root) throw new Error('Missing audit root: ' + rootSelector);
  const half = value => Math.abs(value - Math.round(value * 2) / 2) <= 1e-6;
  const integer = value => Math.abs(value - Math.round(value)) <= 1e-6;
  const frameProperties = ['x', 'y', 'width', 'height'];
  const properties = ['width', 'height', 'font-size', 'line-height', 'letter-spacing', 'word-spacing',
    'border-top-left-radius', 'border-top-right-radius', 'border-bottom-left-radius', 'border-bottom-right-radius',
    'margin-top', 'margin-right', 'margin-bottom', 'margin-left',
    'padding-top', 'padding-right', 'padding-bottom', 'padding-left',
    'row-gap', 'column-gap', 'top', 'right', 'bottom', 'left'];
  const systemTypographyProperties = new Set(['font-size', 'line-height', 'letter-spacing', 'word-spacing']);
  const allElements = [root, ...root.querySelectorAll('*')];
  const origin = root.getBoundingClientRect();
  if (!origin.width || !origin.height) throw new Error('Audit root must be visible');
  const selector = element => {
    if (element === root) return rootSelector;
    const parts = [];
    for (let e = element; e && e !== root; e = e.parentElement) {
      const position = [...e.parentElement.children].indexOf(e) + 1;
      parts.unshift(e.tagName.toLowerCase() + ':nth-child(' + position + ')');
    }
    return rootSelector + ' > ' + parts.join(' > ');
  };
  const visible = allElements.filter(element => {
    if (element.ownerSVGElement) return false; // SVG paths/masks/embedded image nodes are not page boxes.
    const style = getComputedStyle(element), rect = element.getBoundingClientRect();
    return style.display !== 'none' && style.visibility !== 'hidden' && rect.width > 0 && rect.height > 0;
  });
  const pseudoExists = (element, pseudo) => {
    const style = getComputedStyle(element, pseudo);
    return style.content !== 'none' && style.content !== 'normal' && style.display !== 'none';
  };
  const integerOnlySelectors = options.integerOnlySelectors || [];
  if (!Array.isArray(integerOnlySelectors)) throw new Error('integerOnlySelectors must be an array');
  for (const value of integerOnlySelectors) {
    if (typeof value !== 'string' || !value || !allElements.some(element => element.matches(value)))
      throw new Error('Integer-only selector matched no elements: ' + value);
  }
  const hardRules = options.hardIntegerRules || [];
  for (const rule of hardRules) {
    if (!rule.selector || !Array.isArray(rule.properties) || !rule.properties.length)
      throw new Error('Every integer rule requires selector and properties');
    if (!allElements.some(element => element.matches(rule.selector)))
      throw new Error('Integer rule matched no elements: ' + rule.selector);
  }
  const halfPixelAllowances = options.halfPixelAllowances || [];
  const exceptions = options.exceptions || [];
  if (!Array.isArray(halfPixelAllowances) || !Array.isArray(exceptions))
    throw new Error('halfPixelAllowances and exceptions must be arrays');
  const ids = new Set();
  function prepare(entry, index, type) {
    if (!entry.selector || !Array.isArray(entry.properties) || !entry.properties.length ||
        entry.properties.some(property => typeof property !== 'string' || !property) ||
        typeof entry.reason !== 'string' || !entry.reason.trim())
      throw new Error('Every allowance/exception requires selector, properties and reason');
    if (!['frame', 'computed', 'pseudo'].includes(entry.target))
      throw new Error('Every allowance/exception requires target: frame, computed or pseudo');
    if (entry.target === 'pseudo' ? !['::before', '::after'].includes(entry.pseudo) : entry.pseudo != null)
      throw new Error('Only target:pseudo uses an explicit pseudo:::before or ::after');
    const allowedProperties = entry.target === 'frame' ? frameProperties : properties;
    if (entry.properties.some(property => !allowedProperties.includes(property)))
      throw new Error('Unsupported exact property for ' + entry.target);
    if (type === 'half' && (entry.scope !== 'small-detail' || !Number.isInteger(entry.expectedMatches) || entry.expectedMatches < 1))
      throw new Error('Half-pixel allowances require scope:small-detail and positive integer expectedMatches');
    if (type === 'system' && (entry.kind !== 'verified-system-resource' || typeof entry.source !== 'string' || !entry.source.trim()))
      throw new Error('System exceptions require kind:verified-system-resource and source');
    if (entry.expectedMatches != null && (!Number.isInteger(entry.expectedMatches) || entry.expectedMatches < 1))
      throw new Error('expectedMatches must be a positive integer');
    const id = entry.id || type + '-' + (index + 1);
    if (ids.has(id)) throw new Error('Duplicate allowance/exception id: ' + id);
    ids.add(id);
    const targets = visible.filter(element => element.matches(entry.selector) &&
      (entry.target !== 'pseudo' || pseudoExists(element, entry.pseudo)));
    return {...entry, id, type, actualMatches: targets.length,
      matchCountPassed: entry.expectedMatches == null || targets.length === entry.expectedMatches,
      actualTargets: targets.map(element => ({selector: selector(element), target: entry.target, pseudo: entry.pseudo || null})),
      actualFindings: [], approvedFindings: []};
  }
  const allowanceRecords = halfPixelAllowances.map((entry, index) => prepare(entry, index, 'half'));
  const systemExceptionRecords = exceptions.map((entry, index) => prepare(entry, index, 'system'));
  const records = [...allowanceRecords, ...systemExceptionRecords];
  const configurationIssues = records.filter(record => !record.matchCountPassed).map(record => ({
    id: record.id, kind: 'expected-matches-mismatch', expectedMatches: record.expectedMatches, actualMatches: record.actualMatches
  }));
  function integerReasons(element, target, property) {
    const reasons = [];
    if (element === root) reasons.push('root-always-integer');
    if (element.tagName.toLowerCase() === 'img') reasons.push('image-always-integer');
    for (const value of integerOnlySelectors) if (element.matches(value)) reasons.push('integerOnlySelector:' + value);
    if (target !== 'pseudo') for (const rule of hardRules)
      if (element.matches(rule.selector) && rule.properties.includes(property)) reasons.push('hardIntegerRule:' + rule.selector);
    return reasons;
  }
  function classify(element, target, pseudo, entry) {
    const value = entry.value, offInteger = !integer(value), halfOnly = offInteger && half(value);
    const reasons = integerReasons(element, target, entry.property);
    const finding = {selector: selector(element) + (pseudo || ''), target, pseudo: pseudo || null,
      ...entry, offInteger, offHalfGrid: !half(value), halfOnly, integerRequired: reasons.length > 0,
      integerReasons: reasons, exceptions: [], allowanceReviews: []};
    if (!offInteger) return finding;
    for (const record of records.filter(record => record.target === target &&
        (record.pseudo || null) === (pseudo || null) && element.matches(record.selector) && record.properties.includes(entry.property))) {
      let rejection = null;
      if (reasons.length) rejection = 'integer-only-target';
      else if (!record.matchCountPassed) rejection = 'expected-matches-mismatch';
      else if (record.type === 'half' && !halfOnly) rejection = 'not-a-half-pixel-detail';
      else if (record.type === 'system' && (target === 'frame' || !systemTypographyProperties.has(entry.property)))
        rejection = 'system-resource-exception-cannot-exempt-layout';
      const review = {id: record.id, type: record.type, approved: rejection === null, rejection};
      const hit = {selector: finding.selector, target, pseudo: pseudo || null, property: entry.property,
        component: entry.component == null ? null : entry.component, value, approved: review.approved, rejection};
      record.actualFindings.push(hit);
      finding.allowanceReviews.push(review);
      if (review.approved) {
        record.approvedFindings.push(hit);
        finding.exceptions.push({id: record.id, type: record.type, selector: record.selector, target,
          pseudo: pseudo || null, reason: record.reason, source: record.source || null, kind: record.kind || null});
      }
    }
    finding.approved = finding.exceptions.length > 0;
    return finding;
  }
  function readStyle(element, style, target, pseudo) {
    return properties.flatMap(property => style.getPropertyValue(property).trim().split(/\s+/).flatMap((token, index) => {
      const match = token.match(/^(-?\d*\.?\d+)px$/);
      return match ? [classify(element, target, pseudo, {property, component: index, value: Number(match[1])})] : [];
    }));
  }
  const observations = [], computed = [], pseudos = [], rendering = [], unreadableHardIntegerRules = [];
  for (const element of visible) {
    const rect = element.getBoundingClientRect(), style = getComputedStyle(element), id = selector(element);
    const frame = {x: rect.x - origin.x, y: rect.y - origin.y, width: rect.width, height: rect.height};
    const entries = Object.entries(frame).map(([property, value]) => classify(element, 'frame', null,
      {property, value, nearestHalf: Math.round(value * 2) / 2, nearestInteger: Math.round(value)}));
    observations.push({selector: id, tag: element.tagName.toLowerCase(), className: element.getAttribute('class') || '',
      frame, issues: entries.filter(entry => entry.offHalfGrid), nonIntegerIssues: entries.filter(entry => entry.offInteger)});
    computed.push({selector: id, entries: readStyle(element, style, 'computed', null)});
    for (const pseudo of ['::before', '::after']) if (pseudoExists(element, pseudo))
      pseudos.push({selector: id + pseudo, entries: readStyle(element, getComputedStyle(element, pseudo), 'pseudo', pseudo)});
    for (const rule of hardRules.filter(rule => element.matches(rule.selector))) for (const property of rule.properties) {
      const raw = style.getPropertyValue(property).trim();
      const value = property in frame ? frame[property] : /^-?\d*\.?\d+px$/.test(raw) ? Number.parseFloat(raw) : NaN;
      if (!Number.isFinite(value)) unreadableHardIntegerRules.push({selector: id, target: 'computed', property,
        value: raw, integerReasons: ['hardIntegerRule:' + rule.selector], reason: 'not-a-finite-px-value'});
    }
    if (style.filter !== 'none') rendering.push({selector: id, kind: 'filter-review', value: style.filter});
    if (style.zoom !== '1' && style.zoom !== 'normal') rendering.push({selector: id, kind: 'whole-element-zoom', value: style.zoom});
    if (style.transform !== 'none') {
      const matrix = new DOMMatrix(style.transform);
      if (!matrix.is2D || Math.abs(matrix.a - 1) > 1e-6 || Math.abs(matrix.d - 1) > 1e-6 || Math.abs(matrix.b) > 1e-6 || Math.abs(matrix.c) > 1e-6)
        rendering.push({selector: id, kind: 'scale-rotation-skew-review', value: style.transform});
    }
  }
  const frameIssues = observations.flatMap(observation => observation.issues);
  const styleIssues = computed.flatMap(observation => observation.entries.filter(entry => entry.offHalfGrid));
  const pseudoIssues = pseudos.flatMap(observation => observation.entries.filter(entry => entry.offHalfGrid));
  const frameNonIntegerIssues = observations.flatMap(observation => observation.nonIntegerIssues);
  const computedNonIntegerIssues = computed.flatMap(observation => observation.entries.filter(entry => entry.offInteger));
  const pseudoNonIntegerIssues = pseudos.flatMap(observation => observation.entries.filter(entry => entry.offInteger));
  const nonIntegerFindings = [...frameNonIntegerIssues, ...computedNonIntegerIssues, ...pseudoNonIntegerIssues];
  const unexcepted = list => list.filter(entry => !entry.exceptions.length);
  const numericViolations = unexcepted(nonIntegerFindings);
  const hardIntegerViolations = [...nonIntegerFindings.filter(entry => entry.integerRequired), ...unreadableHardIntegerRules];
  const approvedHalfPixelFindings = nonIntegerFindings.filter(entry => entry.exceptions.some(exception => exception.type === 'half'));
  const approvedSystemFindings = nonIntegerFindings.filter(entry => entry.exceptions.some(exception => exception.type === 'system'));
  const halfPixelRarityReviewRequired = approvedHalfPixelFindings.length > 0;
  const halfPixelRarityReviewNote = typeof options.halfPixelRarityReviewNote === 'string' ? options.halfPixelRarityReviewNote.trim() : '';
  const halfPixelRarityReviewSatisfied = !halfPixelRarityReviewRequired || halfPixelRarityReviewNote.length > 0;
  const visibleSet = new Set(visible);
  const images = [...root.querySelectorAll('img')].filter(element => visibleSet.has(element)).map(element => {
    const rect = element.getBoundingClientRect(), src = element.getAttribute('src') || '';
    return {selector: selector(element), src: src.startsWith('data:') ? '[embedded:' + src.slice(5, src.indexOf(';')) + ']' : src,
      loaded: element.complete && element.naturalWidth > 0, naturalWidth: element.naturalWidth, naturalHeight: element.naturalHeight,
      frame: {x: rect.x - origin.x, y: rect.y - origin.y, width: rect.width, height: rect.height}, objectFit: getComputedStyle(element).objectFit};
  });
  return {
    schemaVersion: 2, numericPolicy: 'integer-default-explicit-small-detail-half-v1.1.1',
    canvas: {x: origin.x, y: origin.y, width: origin.width, height: origin.height},
    viewport: {width: innerWidth, height: innerHeight, devicePixelRatio},
    summary: {elementCount: observations.length, frameValueCount: observations.length * 4,
      rawFrameOffHalfGrid: frameIssues.length, rawComputedOffHalfGrid: styleIssues.length, rawPseudoOffHalfGrid: pseudoIssues.length,
      frameOffHalfGrid: unexcepted(frameIssues).length, computedOffHalfGrid: unexcepted(styleIssues).length,
      pseudoOffHalfGrid: unexcepted(pseudoIssues).length,
      halfGridDiagnosticPassed: unexcepted([...frameIssues, ...styleIssues, ...pseudoIssues]).length === 0,
      frameNonInteger: frameNonIntegerIssues.length, computedNonInteger: computedNonIntegerIssues.length,
      pseudoNonInteger: pseudoNonIntegerIssues.length, rawNonInteger: nonIntegerFindings.length,
      rawHalfOnly: nonIntegerFindings.filter(entry => entry.halfOnly).length,
      approvedHalfPixelFindings: approvedHalfPixelFindings.length, approvedSystemFindings: approvedSystemFindings.length,
      numericViolations: numericViolations.length, hardIntegerViolations: hardIntegerViolations.length,
      configurationIssues: configurationIssues.length, halfPixelRarityReviewRequired, halfPixelRarityReviewSatisfied,
      imageCount: images.length, missingImages: images.filter(element => !element.loaded).length,
      numericPassed: numericViolations.length === 0 && hardIntegerViolations.length === 0 &&
        configurationIssues.length === 0 && halfPixelRarityReviewSatisfied},
    frameIssues, styleIssues, pseudoIssues, frameNonIntegerIssues, computedNonIntegerIssues, pseudoNonIntegerIssues,
    nonIntegerFindings, numericViolations, hardIntegerViolations, approvedHalfPixelFindings, approvedSystemFindings,
    configurationIssues, rendering, observations, computed, pseudos, images,
    integerOnlySelectors, hardIntegerRules: hardRules, halfPixelAllowances, exceptions,
    allowanceRecords, systemExceptionRecords, halfPixelRarityReviewNote,
    halfPixelRarityReviewMethod: 'Explicit per-item review note; no size, count-percentage or automatic rarity threshold.',
    boundary: 'Visible DOM frames and computed px only; all noninteger and half-grid findings retained. Root and actual IMG boxes cannot be exempted; explicit integer-only selectors protect every audited property. Half-grid success is diagnostic only. System exceptions cover precise internal typography, never layout. Not pixel MAE, image-content fidelity, unseen-state acceptance, a glyph-ink audit, or proof that a human rarity review occurred. Rendering review findings are separate.'
  };
}
if (typeof module !== 'undefined' && module.exports) module.exports = auditPage;
