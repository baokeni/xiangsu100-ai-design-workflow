/* Serialize this function with page.evaluate(collectAssetUsage, options).
 * It never launches a browser or fetches a URL. See references/asset-adoption.md.
 */
async function collectAssetUsage(options = {}) {
  const manifest = options.manifest || {};
  const state = options.state == null ? null : String(options.state);
  const hex64 = value => typeof value === 'string' && /^[a-f0-9]{64}$/i.test(value);
  const canonical = value => {
    try { const url = new URL(value, document.baseURI); url.hash = ''; return url.href; }
    catch (_) { return null; }
  };
  // A small SHA-256 fallback keeps data URI checking usable in non-secure contexts.
  const digest = async bytes => {
    if (globalThis.crypto && crypto.subtle) {
      return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)), x => x.toString(16).padStart(2, '0')).join('');
    }
    const constants = [0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
    const size = Math.ceil((bytes.length + 9) / 64) * 64;
    const data = new Uint8Array(size); data.set(bytes); data[bytes.length] = 128;
    const view = new DataView(data.buffer); const bitLength = bytes.length * 8;
    view.setUint32(size - 8, Math.floor(bitLength / 0x100000000)); view.setUint32(size - 4, bitLength >>> 0);
    const h = [0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19];
    const rotate = (x, n) => (x >>> n) | (x << (32 - n));
    for (let offset = 0; offset < size; offset += 64) {
      const w = new Uint32Array(64);
      for (let i = 0; i < 16; i++) w[i] = view.getUint32(offset + i * 4);
      for (let i = 16; i < 64; i++) {
        const x = w[i - 15], y = w[i - 2];
        w[i] = (w[i - 16] + (rotate(x,7)^rotate(x,18)^(x>>>3)) + w[i - 7] + (rotate(y,17)^rotate(y,19)^(y>>>10))) >>> 0;
      }
      let [a,b,c,d,e,f,g,j] = h;
      for (let i = 0; i < 64; i++) {
        const t1 = (j + (rotate(e,6)^rotate(e,11)^rotate(e,25)) + ((e&f)^(~e&g)) + constants[i] + w[i]) >>> 0;
        const t2 = ((rotate(a,2)^rotate(a,13)^rotate(a,22)) + ((a&b)^(a&c)^(b&c))) >>> 0;
        j=g; g=f; f=e; e=(d+t1)>>>0; d=c; c=b; b=a; a=(t1+t2)>>>0;
      }
      [a,b,c,d,e,f,g,j].forEach((value,i) => { h[i]=(h[i]+value)>>>0; });
    }
    return h.map(x => x.toString(16).padStart(8,'0')).join('');
  };
  const dataBytes = url => {
    url = canonical(url) || url; // A URL fragment is not part of the image body.
    const comma = url.indexOf(','); if (comma < 0) throw new Error('invalid data URI');
    const header = url.slice(5, comma), payload = url.slice(comma + 1);
    if (/;base64(?:;|$)/i.test(header)) {
      const binary = atob(payload.replace(/\s/g, ''));
      return Uint8Array.from(binary, x => x.charCodeAt(0));
    }
    const bytes = [];
    for (let i = 0; i < payload.length;) {
      if (payload[i] === '%' && /^[0-9a-f]{2}$/i.test(payload.slice(i + 1, i + 3))) {
        bytes.push(parseInt(payload.slice(i + 1, i + 3), 16)); i += 3;
      } else {
        const cp = payload.codePointAt(i), character = String.fromCodePoint(cp);
        bytes.push(...new TextEncoder().encode(character)); i += character.length;
      }
    }
    return new Uint8Array(bytes);
  };
  const fingerprints = Array.isArray(options.responseFingerprints) ? options.responseFingerprints : [];
  const fingerprintFor = url => {
    const matches = fingerprints.filter(item => canonical(item.url) === canonical(url) && item.bodySource === 'browser-response' && hex64(item.sha256) && Number.isInteger(item.byteLength) && item.byteLength > 0);
    const hashes = new Set(matches.map(item => item.sha256.toLowerCase()));
    return hashes.size === 1 ? matches[matches.length - 1] : null;
  };
  const resource = async url => {
    const result = {url: url || null, sha256: null, evidenceSource: null, byteLength: null, responseLoaded: false, issue: null};
    if (!url) { result.issue = 'missing-resource-url'; return result; }
    if (/^data:/i.test(url)) {
      try { const bytes = dataBytes(url); result.sha256 = await digest(bytes); result.byteLength = bytes.length; result.evidenceSource = 'data-uri-bytes'; result.responseLoaded = bytes.length > 0; }
      catch (_) { result.issue = 'invalid-data-uri'; }
      return result;
    }
    const fp = fingerprintFor(url);
    if (!fp) { result.issue = 'missing-or-ambiguous-browser-response-fingerprint'; return result; }
    result.sha256 = fp.sha256.toLowerCase(); result.byteLength = fp.byteLength;
    result.evidenceSource = 'browser-response'; result.responseLoaded = fp.loaded === true;
    return result;
  };
  const visibility = element => {
    const rect = element.getBoundingClientRect(); const reasons = [];
    for (let node = element; node && node.nodeType === 1; node = node.parentElement) {
      const cs = getComputedStyle(node);
      if (cs.display === 'none') reasons.push('display-none');
      if (cs.visibility === 'hidden' || cs.visibility === 'collapse') reasons.push('visibility-hidden');
      if (Number(cs.opacity) === 0) reasons.push('opacity-zero');
      if (cs.contentVisibility === 'hidden') reasons.push('content-visibility-hidden');
      if (node.hidden) reasons.push('hidden-attribute');
      if (cs.clipPath && cs.clipPath !== 'none') reasons.push('complex-clip-unverified');
      if (cs.clip && cs.clip !== 'auto') reasons.push('legacy-clip-unverified');
      if (cs.maskImage && cs.maskImage !== 'none') reasons.push('mask-visibility-unverified');
      if (/opacity\(\s*0(?:\.0+)?\s*\)/.test(cs.filter || '')) reasons.push('filter-opacity-zero');
      if (node !== element && /^(hidden|clip|scroll|auto)$/.test(cs.overflowX || cs.overflow || '') && /^(hidden|clip|scroll|auto)$/.test(cs.overflowY || cs.overflow || '')) {
        const ancestor = node.getBoundingClientRect();
        if (ancestor.width <= 0 || ancestor.height <= 0 || rect.right <= ancestor.left || rect.left >= ancestor.right || rect.bottom <= ancestor.top || rect.top >= ancestor.bottom) reasons.push('fully-clipped-by-ancestor');
      }
    }
    if (rect.width <= 0 || rect.height <= 0 || !element.getClientRects().length) reasons.push('zero-display-box');
    // This intentionally makes no claim about overlap, clipping, or artistic quality.
    return {visible: reasons.length === 0, visibilityReasons: [...new Set(reasons)], box: {x:rect.x,y:rect.y,width:rect.width,height:rect.height}, inViewport:rect.bottom>0 && rect.right>0 && rect.top<innerHeight && rect.left<innerWidth};
  };
  const observations = [];
  for (const asset of Array.isArray(manifest.assets) ? manifest.assets : []) {
    for (let useIndex = 0; useIndex < (Array.isArray(asset.uses) ? asset.uses.length : 0); useIndex++) {
      const use = asset.uses[useIndex];
      const record = {assetId:asset.id,useIndex,selector:use.selector,property:use.property,state,requestedState:use.state || null,matchCount:null,targets:[],collectionIssue:null};
      observations.push(record);
      if (use.state != null && use.state !== state) { record.collectionIssue='state-not-entered'; continue; }
      if (!['src','background-image'].includes(use.property)) { record.collectionIssue='unsupported-property'; continue; }
      let matches;
      try { matches=[...document.querySelectorAll(use.selector)]; }
      catch (_) { record.collectionIssue='invalid-selector'; continue; }
      record.matchCount=matches.length;
      for (let index=0; index<matches.length; index++) {
        const element=matches[index], cs=getComputedStyle(element);
        const target={index,tagName:element.tagName.toLowerCase(),src:element.getAttribute('src'),srcset:element.getAttribute('srcset'),currentSrc:element.currentSrc || null,backgroundImage:cs.backgroundImage,...visibility(element),loaded:false,resource:null,collectionIssue:null};
        record.targets.push(target);
        if (use.property === 'src') {
          if (!(element instanceof HTMLImageElement)) { target.collectionIssue='src-target-is-not-img'; continue; }
          target.resource=await resource(element.currentSrc || null);
          target.loaded=element.complete && element.naturalWidth>0 && element.naturalHeight>0;
          target.naturalWidth=element.naturalWidth; target.naturalHeight=element.naturalHeight;
        } else {
          if (/image-set\s*\(/i.test(cs.backgroundImage)) { target.collectionIssue='css-image-set-selection-unverified'; continue; }
          const urls=[]; const pattern=/url\(\s*(?:"((?:\\.|[^"\\])*)"|'((?:\\.|[^'\\])*)'|([^)]*))\s*\)/g;
          let match;
          while ((match=pattern.exec(cs.backgroundImage))) urls.push((match[1] ?? match[2] ?? match[3]).trim().replace(/\\(["'\\()])/g,'$1'));
          target.backgroundUrls=urls;
          target.resource=await resource(urls[use.backgroundIndex || 0] || null);
          target.loaded=target.resource.responseLoaded;
        }
      }
    }
  }
  const documentFingerprint=fingerprintFor(location.href);
  const binding=documentFingerprint && documentFingerprint.resourceType === 'document' && documentFingerprint.loaded === true;
  return {schemaVersion:1,evidenceKind:'browser',collector:'collect-asset-usage/1',htmlSha256:binding ? documentFingerprint.sha256.toLowerCase() : options.htmlSha256 || null,htmlBindingVerified:!!binding,manifestSha256:options.manifestSha256 || null,documentUrl:location.href,state,capturedAt:new Date().toISOString(),viewport:{width:innerWidth,height:innerHeight,dpr:devicePixelRatio},observations,boundary:['Caller supplies bodies captured from this navigation; no fetch is performed.','Visibility checks do not prove absence of overlap or clipping, or image artistic fidelity.']};
}

if (typeof module !== 'undefined' && module.exports) module.exports = {collectAssetUsage};
