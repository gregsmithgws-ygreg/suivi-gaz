(() => {
  const f = document.getElementById('f-rest'), err = document.getElementById('err');
  const info = document.getElementById('info'), calc = document.getElementById('calc');
  const box = document.getElementById('cerfa-box'), list = document.getElementById('cerfa-list'), lies = document.getElementById('cerfa-lies');
  let cur = null;
  const n = (v) => parseFloat(String(v).replace(',', '.'));
  function recalc() {
    const t = n(f.tare_kg.value), p = n(f.poids_affiche_kg.value);
    calc.textContent = (isFinite(t) && isFinite(p)) ? `Gaz = ${(p - t).toFixed(3)} kg` + (p - t < 0 ? ' ⚠ poids < tare' : '') : '';
  }
  f.tare_kg.oninput = f.poids_affiche_kg.oninput = recalc;
  f.numero.onchange = async () => {
    cur = null; box.classList.add('hidden'); info.textContent = '';
    const v = f.numero.value.trim(); if (!v) return;
    const r = await fetch('/api/bouteille/' + encodeURIComponent(v)); const j = await r.json();
    if (!j.ok) { info.textContent = j.error; return; }
    cur = j.bouteille;
    info.textContent = `${cur.etat === 'neuf' ? 'Neuf' : 'Usagé'} · stock théorique ${cur.masse_kg} kg · statut ${cur.statut}`;
    if (!f.tare_kg.value) f.tare_kg.value = cur.tare_kg;
    if (cur.etat === 'neuf' && !f.poids_affiche_kg.value) f.poids_affiche_kg.value = cur.tare_kg;
    if (cur.etat === 'usage') {
      box.classList.remove('hidden');
      const deja = new Set(cur.cerfa_lies.map(c => c.id));
      lies.textContent = cur.cerfa_lies.length ? 'Déjà liés : ' + cur.cerfa_lies.map(c => c.numero).join(', ') : 'Aucun CERFA lié encore.';
      list.innerHTML = cur.cerfa_dispo.map(c => `<label style="flex-direction:row;gap:8px"><input type="checkbox" value="${c.id}" ${deja.has(c.id) ? 'checked' : ''}> ${c.numero} — ${c.client} (${c.date_saisie})</label>`).join('');
    }
    recalc();
  };
  f.onsubmit = async (e) => {
    e.preventDefault(); err.classList.add('hidden');
    const p = { numero: f.numero.value, date: f.date.value, tare_kg: f.tare_kg.value, poids_affiche_kg: f.poids_affiche_kg.value, notes: f.notes.value,
      cerfa_ids: [...list.querySelectorAll('input:checked')].map(i => +i.value) };
    const r = await fetch('/api/restitution', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(p) });
    const j = await r.json();
    if (j.ok) location.href = '/dash'; else { err.textContent = j.error; err.classList.remove('hidden'); }
  };
})();
