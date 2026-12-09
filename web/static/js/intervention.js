(() => {
  const f = document.getElementById('f-int'), err = document.getElementById('err');
  let B = { neuf: [], usage: [] };
  const opt = (b) => `<option value="${b.id}">${b.numero} · ${b.fluide} · ${b.masse_kg} kg (${b.detenteur})</option>`;
  const fl = () => (window.FLUIDES || []).map(x => `<option value="${x.id}">${x.code}</option>`).join('');
  fetch('/api/bouteilles').then(r => r.json()).then(d => { B = d; });
  function rm(el) { const b = document.createElement('button'); b.type = 'button'; b.className = 'btn small'; b.textContent = '✕'; b.onclick = () => el.remove(); el.appendChild(b); }
  document.getElementById('add-charge').onclick = () => {
    const d = document.createElement('div'); d.className = 'line charge';
    d.innerHTML = `<label>Bouteille neuf<select name="b">${B.neuf.map(opt).join('') || '<option value="">aucune dispo</option>'}</select></label>
      <label>kg chargés<input name="kg" inputmode="decimal"></label><span></span>`;
    rm(d); document.getElementById('charges').appendChild(d);
  };
  document.getElementById('add-recup').onclick = () => {
    const d = document.createElement('div'); d.className = 'line recup';
    d.innerHTML = `<label>Bouteille usagée<select name="b"><option value="">+ nouvelle bouteille…</option>${B.usage.map(opt).join('')}</select></label>
      <label>kg récupérés<input name="kg" inputmode="decimal"></label>
      <label>N° CERFA<input name="cerfa"></label>
      <div class="newb"><label>N° / SN nouvelle<input name="nn"></label><label>Fluide<select name="nf">${fl()}</select></label><label>Tare (kg)<input name="nt" inputmode="decimal"></label></div>`;
    const sel = d.querySelector('select[name=b]'), nb = d.querySelector('.newb');
    sel.onchange = () => nb.classList.toggle('hidden', !!sel.value);
    rm(d); document.getElementById('recups').appendChild(d);
  };
  f.onsubmit = async (e) => {
    e.preventDefault(); err.classList.add('hidden');
    const q = (el, n) => el.querySelector(`[name=${n}]`).value;
    const p = {
      date: f.date.value, client_id: f.client_id.value || null, client_nom: f.client_nom.value,
      equipement: f.equipement.value, notes: f.notes.value,
      charges: [...document.querySelectorAll('.line.charge')].map(l => ({ bouteille_id: q(l, 'b'), masse_kg: q(l, 'kg') })),
      recup: [...document.querySelectorAll('.line.recup')].map(l => ({ bouteille_id: q(l, 'b') || null, masse_kg: q(l, 'kg'), cerfa_numero: q(l, 'cerfa'), new_numero: q(l, 'nn'), new_fluide_id: q(l, 'nf'), new_tare_kg: q(l, 'nt') })),
    };
    const r = await fetch('/api/intervention', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(p) });
    const j = await r.json();
    if (j.ok) location.href = '/dash'; else { err.textContent = j.error; err.classList.remove('hidden'); }
  };
})();
