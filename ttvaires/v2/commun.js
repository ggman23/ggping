/* CVTT Vaires, version 2 : code commun à toutes les pages.
   Données : v2/donnees/<nom>.json.chiffre, chiffrées avec la clé du club (même mot de passe et même clé
   mémorisée que /club/). Aucune donnée n'est dans les pages elles-mêmes. */
"use strict";
const V2 = (() => {
  const SEL = "__SEL__", ITERATIONS = __ITERATIONS__, MAJ = "__MAJ__", VERSION = "__VERSION__";
  const CLE = "cvtt-vaires-cle-club";  // la clé de /club/ : un membre connecté à l'espace club l'est ici aussi
  const RACINE = document.documentElement.dataset.racine || "./";
  const PAGE = document.documentElement.dataset.page || "accueil";
  const $ = (s, r = document) => r.querySelector(s);
  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const lire = (k, s = localStorage) => { try { return s.getItem(k); } catch (e) { return null; } };
  const ecrire = (k, v, s = localStorage) => { try { v == null ? s.removeItem(k) : s.setItem(k, v); } catch (e) { /* navigation privée */ } };

  /* ---------- Réglages de l'appareil (taille du texte, thème), appliqués avant tout affichage ---------- */
  const R = { moi: "cvtt-v2-moi", taille: "cvtt-v2-taille", theme: "cvtt-v2-theme", admin: "cvtt-v2-admin",
              visite: "cvtt-v2-visite", precedente: "cvtt-v2-precedente", dernier: "cvtt-v2-dernier", equipe: "cvtt-v2-equipe" };
  const appliquer = () => {
    const t = lire(R.taille), th = lire(R.theme);
    t ? document.documentElement.dataset.taille = t : delete document.documentElement.dataset.taille;
    th ? document.documentElement.dataset.theme = th : delete document.documentElement.dataset.theme;
  };
  appliquer();

  /* ---------- Dates parlantes ---------- */
  const JOURS = ["dimanche", "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi"];
  const MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"];
  const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const AUJ = (() => { const q = new URLSearchParams(location.search).get("date"); return /^\d{4}-\d{2}-\d{2}$/.test(q || "") ? q : iso(new Date()); })();
  const enDate = (s) => { const [a, m, j] = s.slice(0, 10).split("-").map(Number); return new Date(a, m - 1, j); };
  const ecart = (s) => Math.round((enDate(s) - enDate(AUJ)) / 864e5);
  const MOIS_C = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."];
  const dateCourte = (s) => { const d = enDate(s); return `${JOURS[d.getDay()].slice(0, 3)}. ${d.getDate()} ${MOIS_C[d.getMonth()]}`; };
  const dateLongue = (s) => { const d = enDate(s); return `${JOURS[d.getDay()]} ${d.getDate()} ${MOIS[d.getMonth()]}${d.getFullYear() !== enDate(AUJ).getFullYear() ? " " + d.getFullYear() : ""}`; };
  const relatif = (s) => {
    const n = ecart(s);
    if (n === 0) return "aujourd'hui";
    if (n === 1) return "demain";
    if (n === -1) return "hier";
    if (n > 1 && n < 7) return JOURS[enDate(s).getDay()];
    if (n >= 7 && n < 14) return `${JOURS[enDate(s).getDay()]} prochain`;
    if (n >= 14) return `dans ${n} jours`;
    return `il y a ${-n} jours`;
  };
  const heure = (h) => h ? h.replace(":", "h").replace(/h00$/, "h") : "";

  /* ---------- Déchiffrement ---------- */
  const octets = (b) => Uint8Array.from(atob(b), (c) => c.charCodeAt(0));
  const b64 = (o) => btoa(String.fromCharCode(...o));
  let cle = null;
  async function deriver(mdp) {
    const base = await crypto.subtle.importKey("raw", new TextEncoder().encode(mdp), "PBKDF2", false, ["deriveBits"]);
    return new Uint8Array(await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt: new TextEncoder().encode(SEL), iterations: ITERATIONS }, base, 256));
  }
  async function ouvrir(brut, k = cle) {
    const cleAes = await crypto.subtle.importKey("raw", k, "AES-GCM", false, ["decrypt"]);
    const clair = await crypto.subtle.decrypt({ name: "AES-GCM", iv: brut.slice(0, 12) }, cleAes, brut.slice(12));
    return new Uint8Array(await new Response(new Blob([clair]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer());
  }
  async function brut(chemin) {
    const r = await fetch(`${chemin}?v=${encodeURIComponent(MAJ || VERSION)}`);
    if (!r.ok) throw new Error(`fichier introuvable (${r.status})`);
    return new Uint8Array(await r.arrayBuffer());
  }
  const memoire = {};
  function donnees(nom) {  // données de la v2 : promesse gardée (un seul téléchargement par page)
    if (!memoire[nom]) memoire[nom] = brut(`${RACINE}donnees/${nom}.json.chiffre`).then((b) => ouvrir(b))
      .then((o) => JSON.parse(new TextDecoder().decode(o))).catch((e) => { delete memoire[nom]; throw e; });
    return memoire[nom];
  }
  const facultatif = (nom) => donnees(nom).catch(() => null);
  const TYPES = { html: "text/html;charset=utf-8", png: "image/png", jpg: "image/jpeg", jpeg: "image/jpeg", pdf: "application/pdf",
                  xlsx: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" };
  async function fichierClub(chemin, nom) {  // un document de /club/ (déjà chiffré avec la clé du club)
    const type = TYPES[(nom || chemin).replace(/\.chiffre$/, "").split(".").pop()] || "application/octet-stream";
    return new Blob([await ouvrir(await brut(`${RACINE}../club/${chemin.split("/").map(encodeURIComponent).join("/")}`))], { type });
  }

  /* ---------- Pictogrammes ---------- */
  const I = {
    accueil: '<path d="M3 11.5 12 4l9 7.5"/><path d="M5.5 10v9.5h13V10"/><path d="M10 19.5v-5h4v5"/>',
    equipes: '<path d="M12 3 4.5 6v5.5c0 4.6 3.1 8 7.5 9.5 4.4-1.5 7.5-4.9 7.5-9.5V6z"/><path d="M9 12l2 2 4-4"/>',
    joueurs: '<circle cx="12" cy="8" r="3.6"/><path d="M4.5 20.5c.8-4 3.8-6 7.5-6s6.7 2 7.5 6"/>',
    agenda: '<rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/>',
    club: '<path d="M3.5 7.5A2 2 0 0 1 5.5 5.5h4l2 2h7a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z"/>',
    recherche: '<circle cx="11" cy="11" r="6.5"/><path d="m20 20-4.2-4.2"/>',
    reglages: '<circle cx="12" cy="12" r="3"/><path d="M12 2.5v3M12 18.5v3M21.5 12h-3M5.5 12h-3M18.7 5.3l-2.1 2.1M7.4 16.6l-2.1 2.1M18.7 18.7l-2.1-2.1M7.4 7.4 5.3 5.3"/>',
    retour: '<path d="M15 5 8 12l7 7"/>',
    carte: '<path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0 1 13 0c0 5.4-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.4"/>',
    telecharger: '<path d="M12 4v11M7 10l5 5 5-5M5 20h14"/>',
    partager: '<circle cx="18" cy="5.5" r="2.5"/><circle cx="6" cy="12" r="2.5"/><circle cx="18" cy="18.5" r="2.5"/><path d="m8.2 10.8 7.6-4M8.2 13.2l7.6 4"/>',
    etoile: '<path d="m12 3.5 2.6 5.4 5.9.8-4.3 4.1 1 5.9L12 17l-5.2 2.7 1-5.9L3.5 9.7l5.9-.8z"/>',
    page: '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h6"/>',
    image: '<rect x="3.5" y="4.5" width="17" height="15" rx="2.5"/><circle cx="9" cy="10" r="1.8"/><path d="m20.5 16-5-5-9 8.5"/>',
    externe: '<path d="M14 4h6v6M20 4l-9 9M18 14v5a1.5 1.5 0 0 1-1.5 1.5h-11A1.5 1.5 0 0 1 4 19V7.5A1.5 1.5 0 0 1 5.5 6H10"/>',
  };
  const PICTOS = {  // une forme par compétition, pleine (comme l'image du programme)
    france: '<path fill="currentColor" stroke="none" stroke-linejoin="round" d="M10.6 2.2l2.3 1.6 3.4.9 2.2 2.6 2.3 1.2-.9 2.6.7 3.1-1.6 1.9.5 3.3-2.8 1.3-3.4-.3-1.9 1.9-2.4-1-3-.1-1.7-2.2 1-3.2-2.3-2.4.3-2.6-1.9-2.5 2.8-.7 2.8-1.7z"/>',
    femmes: '<circle cx="12" cy="9" r="4.6" fill="currentColor" stroke="none"/><path fill="currentColor" stroke="none" d="M6.2 10.5c-.6 3.4.3 6 1.6 7.6h8.4c1.3-1.6 2.2-4.2 1.6-7.6-1 3-2.8 4.4-5.8 4.4s-4.8-1.4-5.8-4.4z"/><path fill="currentColor" stroke="none" d="M5.5 21.5c.9-2.4 3.4-3.7 6.5-3.7s5.6 1.3 6.5 3.7z"/>',
    paris: '<path fill="currentColor" stroke="none" d="M11.3 2h1.4l.4 4h-2.2zM10.6 6.5h2.8l1 5.5h-4.8zM9.5 12.5h5l1.2 3h-7.4zM7.7 16h8.6l2.2 6h-3.3c-.6-2.2-1.7-3.4-3.2-3.4S9.4 19.8 8.8 22H5.5z"/>',
    jeunes: '<circle cx="12" cy="5.6" r="2.9" fill="currentColor" stroke="none"/><path fill="currentColor" stroke="none" d="M4.2 4.5 6 3.6l3.3 4.9h5.4L18 3.6l1.8.9-3.6 6.2v4.1l1.7 6.7h-2.6L13.6 15h-3.2l-1.7 6.5H6.1l1.7-6.7v-4.1z"/>',
  };
  const svg = (nom, plein = false) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${plein ? PICTOS[nom] : I[nom]}</svg>`;
  const COMPET = {
    france: { nom: "Championnat de France", court: "France", ordre: 0 },
    femmes: { nom: "Championnat féminin", court: "Femmes", ordre: 1 },
    paris: { nom: "Championnat de Paris", court: "Paris", ordre: 2 },
    jeunes: { nom: "Championnat des jeunes", court: "Jeunes", ordre: 3 },
  };

  /* ---------- Toutes les équipes de Vaires, dans un même format ---------- */
  const joli = (n) => String(n || "").toLowerCase().replace(/(^|[\s'’(/-])([a-zà-ÿ])/g, (m, a, b) => a + b.toUpperCase())
    .replace(/\b(Tt|Ctt|Us|Sp|Ja|Ap|Ep|Se|Cs|As|Astt|Asc|Es|Fc|Ttc|Cvtt|Ttm|Cttb|Uste|Usm|Esm|Ast)\b/g, (m) => m.toUpperCase())
    .replace(/\bS\/M\b/gi, "s/M").replace(/\bSt\b/g, "St").replace(/\b(Le|La|Les|De|Du|Des|Sur|Sous)\b(?!$)/g, (m) => m.toLowerCase())
    .replace(/^(le|la|les)\b/, (m) => m[0].toUpperCase() + m.slice(1));
  const clefFeuille = (numero, feminine, journee) => `${numero}-${feminine ? "F" : "M"}-${journee}`;
  let _equipes = null;
  async function equipes() {
    if (_equipes) return _equipes;
    const [fr, pa, je, fe, fp, fj] = await Promise.all(["france", "paris", "jeunes", "rencontres", "rencontres_paris", "rencontres_jeunes"].map(facultatif));
    // Feuilles de match de chaque championnat (Paris, jeunes : depuis le 28/11)
    const feuillesDe = (d) => Object.fromEntries((d?.rencontres || []).map((r) => [clefFeuille(r.numero, r.feminine, r.journee), r]));
    const parChamp = { france: feuillesDe(fe), femmes: feuillesDe(fe), paris: feuillesDe(fp), jeunes: feuillesDe(fj) };
    const liste = [];
    const ajouter = (src, e, comp) => {
      const num = src.club?.numero;
      const t = { cle: `${comp}-${e.numero}`, comp, nom: e.nom_court || e.libelle, numero: e.numero, division: e.division,
                  poule: e.poule, age: e.age, source: src, brut: e, classement: (e.classement || []).map((l) => ({ ...l, nous: l.club === num })) };
      t.rencontres = (e.rencontres || []).map((r) => {
        const s = r.score, dom = !!r.vaires_domicile, f = parChamp[comp]?.[clefFeuille(e.numero, comp === "femmes", r.journee)] || null;
        // Championnat de France : score en parties (feuille de match), nous d'abord ; Paris, jeunes : en points-parties (API)
        const parties = (comp === "france" || comp === "femmes") && f?.score && f.parties?.length ? f.score : null;
        const points = s ? (dom ? [s[0], s[1]] : [s[1], s[0]]) : null;
        const score = parties || points;
        const adv = r.adversaire;
        return { equipe: t, journee: r.journee, date: (r.date_reelle || r.date || "").slice(0, 10), heure: r.heure, domicile: dom,
                 adversaire: adv ? joli(adv.libelle) : null, advBrut: adv?.libelle, advClub: adv?.club, advNumero: adv?.numero,
                 exempt: !adv, score, issue: score ? (score[0] > score[1] ? "v" : score[0] < score[1] ? "d" : "n") : null,
                 feuille: f || null, analyse: r.analyse || null, salleNom: r.salle?.nom, brut: r };
      });
      const moi = t.classement.find((l) => l.nous);
      t.rang = moi?.rang ?? null; t.points = moi?.points ?? null; t.nbEquipes = t.classement.length;
      liste.push(t);
    };
    for (const e of fr?.equipes || []) ajouter(fr, e, e.championnat === "F" ? "femmes" : "france");
    for (const e of pa?.equipes || []) ajouter(pa, e, "paris");
    for (const e of je?.equipes || []) ajouter(je, e, "jeunes");
    liste.sort((a, b) => COMPET[a.comp].ordre - COMPET[b.comp].ordre || a.numero - b.numero);
    _equipes = liste;
    return liste;
  }
  const rencontres = (liste) => liste.flatMap((t) => t.rencontres).sort((a, b) => a.date.localeCompare(b.date)
    || COMPET[a.equipe.comp].ordre - COMPET[b.equipe.comp].ordre || a.equipe.numero - b.equipe.numero);
  const aVenir = (r) => !r.score && r.date >= AUJ;
  const lienRencontre = (r) => `${RACINE}rencontre/#${r.equipe.cle}/${r.journee}`;
  function salle(r) {  // adresse de la salle : la nôtre à domicile, celle du club adverse sinon
    const src = r.equipe.source;
    const s = r.domicile ? src.club?.salle : src.clubs?.[r.advClub]?.salle;
    if (!s) return null;
    const adresse = [s.adresse, [s.cp, s.ville].filter(Boolean).join(" ")].filter(Boolean).join(", ");
    return { nom: s.nom || r.salleNom, adresse, carte: s.carte };
  }

  /* ---------- Morceaux de page ---------- */
  function carteMatch(r, { avecDate = true, journee = false } = {}) {
    const t = r.equipe;
    const proche = Math.abs(ecart(r.date)) < 14;
    const quand = [avecDate ? (proche ? `${relatif(r.date)} · ${dateCourte(r.date)}` : dateCourte(r.date)) : `J${r.journee}`, heure(r.heure)].filter(Boolean).join(" · ");
    const droite = r.exempt ? '<span class="puce">exempt</span>'
      : r.score ? `<span class="score ${r.issue}">${r.score[0]}–${r.score[1]}</span><span class="puce ${r.domicile ? "dom" : "ext"}">${r.domicile ? "Domicile" : "Extérieur"}</span>`
      : `<span class="puce ${r.domicile ? "dom" : "ext"}">${r.domicile ? "Domicile" : "Extérieur"}</span>`;
    return `<a class="carte match ${t.comp}" href="${lienRencontre(r)}">
      <span class="picto">${svg(t.comp, true)}</span>
      <span class="quoi">${journee ? `<span class="equipe">Journée ${r.journee}</span>` : `<span class="equipe">${esc(t.nom)}</span> <span class="petit">· ${esc(COMPET[t.comp].court)}</span>`}
        <span class="contre">${r.exempt ? "Exempt" : (r.domicile ? "reçoit " : "chez ") + esc(r.adversaire)}</span>
        <span class="quand">${esc(quand)}</span></span>
      <span class="droite">${droite}</span></a>`;
  }
  function courbe(serie, { largeur = 300, hauteur = 70, couleur = "var(--accent)" } = {}) {
    const v = serie.filter((x) => x != null);
    if (v.length < 2) return "";
    const min = Math.min(...v), max = Math.max(...v), e = max - min || 1;
    const pts = serie.map((x, i) => x == null ? null : [i / (serie.length - 1) * (largeur - 8) + 4, hauteur - 6 - (x - min) / e * (hauteur - 12)]).filter(Boolean);
    const d = pts.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`).join(" ");
    const [xd, yd] = pts[pts.length - 1];
    return `<svg class="courbe" viewBox="0 0 ${largeur} ${hauteur}" role="img" aria-label="courbe"><path d="${d} L${xd.toFixed(1)} ${hauteur} L${pts[0][0].toFixed(1)} ${hauteur}Z" fill="${couleur}" opacity=".1"/>
      <path d="${d}" fill="none" stroke="${couleur}" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/><circle cx="${xd}" cy="${yd}" r="4" fill="${couleur}"/></svg>`;
  }
  const nombre = (n) => n == null || n === "" ? "–" : Number(n).toLocaleString("fr-FR", { maximumFractionDigits: 1 });
  const signe = (n) => n > 0 ? `<span class="hausse">+${nombre(n)}</span>` : n < 0 ? `<span class="baisse">${nombre(n)}</span>` : "0";
  const squelettes = (n = 3) => Array.from({ length: n }, () => '<div class="squelette"></div>').join("");

  /* ---------- Joueurs de Vaires (classement virtuel + effectif) ---------- */
  let _joueurs = null;
  async function joueurs() {
    if (_joueurs) return _joueurs;
    const [vi, ef, pr] = await Promise.all(["virtuel", "effectif", "progression"].map(facultatif));
    const parId = {};
    for (const j of ef?.joueurs || []) parId[j.id] = { id: j.id, nom: j.nom, prenom: j.prenom, sexe: j.sexe, categorie: j.categorie_long || j.categorie,
      loisir: j.loisir, officiels: j.points_mensuels ?? j.points, classement: j.classement, habituelle: j.habituelle, effectif: j };
    for (const j of vi?.joueurs || []) parId[j.id] = { ...(parId[j.id] || { id: j.id, nom: j.nom, prenom: j.prenom, sexe: j.sexe, categorie: j.categorie }),
      officiels: j.officiels, virtuels: j.virtuels, classement: j.classement, classementVirtuel: j.classement_virtuel, equipe: j.equipe, v: j.v, d: j.d, virtuel: j };
    for (const j of pr?.joueurs || []) if (parId[j.id]) Object.assign(parId[j.id], { serie: j.serie, tendance: j.tendance });
    _joueurs = Object.values(parId).filter((j) => !j.loisir || j.virtuels != null)
      .map((j) => ({ ...j, nomComplet: `${j.prenom || ""} ${j.nom || ""}`.trim(), gain: j.virtuels != null && j.officiels != null ? j.virtuels - j.officiels : null }))
      .sort((a, b) => (b.virtuels ?? b.officiels ?? 0) - (a.virtuels ?? a.officiels ?? 0));
    return _joueurs;
  }
  const moi = () => lire(R.moi);

  /* ---------- Nouveautés depuis la dernière visite ---------- */
  (() => {  // une visite = plus de 30 minutes sans ouvrir la v2
    const maintenant = Date.now(), derniere = Number(lire(R.visite) || 0);
    if (!derniere || maintenant - derniere > 30 * 60e3) ecrire(R.precedente, String(derniere || maintenant));
    ecrire(R.visite, String(maintenant));
  })();
  const depuis = () => Number(lire(R.precedente) || Date.now());
  const estNouveau = (date) => date && new Date(date).getTime() > depuis();

  /* ---------- Sous-rubriques de chaque onglet (barre de segments en haut de la page) ---------- */
  const SOUS = {
    agenda: [["liste", "Agenda", "agenda/"], ["calendrier", "Calendrier", "agenda/#calendrier"], ["indivs", "Individuels", "indivs/"],
             ["tournois", "Tournois", "tournois/"]],
    equipes: [["vaires", "Équipes de Vaires", "equipes/"], ["clubs", "Clubs du 77", "77/"], ["prereg", "Pré-régionale", "77/#preregionale"],
              ["montees", "Montées", "77/#montees"]],
    joueurs: [["vaires", "Joueurs de Vaires", "joueurs/"], ["doubles", "Doubles et points", "doubles/"], ["77", "Tous les joueurs du 77", "77/#joueurs"]],
  };
  const sousNav = (rubrique, actif) => `<nav class="segments sous" aria-label="Sous-rubriques">${SOUS[rubrique].map(([c, n, l]) =>
    `<a href="${RACINE}${l}" class="${c === actif ? "actif" : ""}"${c === actif ? ' aria-current="page"' : ""}>${esc(n)}</a>`).join("")}</nav>`;

  /* ---------- Vue par équipe : les onglets de la fiche d'une équipe (« Tout sur Vaires 2 ») ----------
     Les pages du site actuel s'ouvrent sur cette équipe seulement (#seule/<code>) ; les images sont celles de l'équipe
     (prochain adversaire, feuille de match, joueurs disponibles et brûlés, progression), comme dans l'espace club. */
  const PAGES_EQUIPE = [["adversaire", "vaires.html", "Adversaire"], ["feuilles", "rencontres_vaires.html", "Feuilles de match"],
    ["doubles", "doubles_vaires.html", "Doubles"], ["poule", "classements_vaires.html", "Poule"], ["effectif", "effectif_vaires.html", "Effectif"],
    ["progression", "progression_vaires.html", "Progression"], ["resultats", "resultats_vaires.html", "Résultats"]];
  const ORDRE_IMAGES = ["adversaires", "rencontres", "effectif", "progression", "pré-régionale", "paris"];
  const codeEquipe = (t) => t.comp === "femmes" ? `v${t.numero}f` : `v${t.numero}`;  // v2, v1f (pages du site) ; Paris, jeunes : v1...
  function imagesEquipe(t, club) {
    const docs = club?.documents || [];
    const suffixe = new RegExp(`_${codeEquipe(t).toUpperCase()}(?:_|\\.)`);
    const rang = (d) => [ORDRE_IMAGES.indexOf(d.groupe), /_complet\./.test(d.fichier) ? 0 : /brules/.test(d.fichier) ? 2 : 1];
    // Paris, jeunes : les images de leur groupe (paris_..., jeunes_...), sans celles des autres équipes du même championnat ;
    // France : celles qui portent le code de l'équipe, hors Paris et jeunes
    const autre = /_V\d+F?(?:_|\.)/i;
    const siennes = (t.comp === "paris" || t.comp === "jeunes"
      ? docs.filter((d) => d.type === "image" && d.groupe === t.comp && (!autre.test(d.fichier) || suffixe.test(d.fichier)))
      : docs.filter((d) => d.type === "image" && !["paris", "jeunes"].includes(d.groupe) && suffixe.test(d.fichier)))
      .map((d, i) => ({ d, i, r: rang(d) })).sort((a, b) => a.r[0] - b.r[0] || a.r[1] - b.r[1] || a.i - b.i).map((x) => x.d);
    if (t.comp === "paris") for (const r of club?.ressources || []) siennes.push(...r.documents.filter((d) => d.type === "image" && /paris/i.test(d.fichier + r.nom)).map((d) => ({ ...d, rubrique: r.nom })));
    return { siennes, club: docs.filter((d) => d.type === "image" && d.groupe === "programme") };
  }
  function ongletsEquipe(t, club) {
    const docs = club?.documents || [], l = [{ id: "resume", nom: "Résumé" }];
    if (t.comp === "paris" || t.comp === "jeunes") {
      l.push({ id: "poule", nom: "Poule et adversaires", externe: `${RACINE}../${t.comp}/#seule/${codeEquipe(t)}` });
      if (t.comp === "paris") l.push({ id: "dispos", nom: "Disponibilités", externe: `${RACINE}../paris/#dispo` });
      // Pages du site avec le sélecteur de championnat : ouvertes sur ce championnat et cette équipe (#paris/seule/v2)
      for (const [id, fichier, nom] of PAGES_EQUIPE.filter(([i]) => ["feuilles", "poule", "resultats", ...(t.comp === "paris" ? ["effectif"] : [])].includes(i))) {
        const d = docs.find((x) => x.fichier === fichier);
        if (d) l.push({ id, nom, doc: d, championnat: t.comp });
      }
    } else {
      for (const [id, fichier, nom] of PAGES_EQUIPE) { const d = docs.find((x) => x.fichier === fichier); if (d) l.push({ id, nom, doc: d }); }
    }
    const im = imagesEquipe(t, club);
    if (im.siennes.length || im.club.length) l.push({ id: "images", nom: im.siennes.length ? `Images (${im.siennes.length})` : "Images", images: im });
    return l;
  }

  /* ---------- Cadre de page : bandeau d'essai, barre du haut, onglets ---------- */
  const ONGLETS = [["accueil", "Accueil", ""], ["equipes", "Équipes", "equipes/"], ["joueurs", "Joueurs", "joueurs/"],
                   ["agenda", "Agenda", "agenda/"], ["club", "Club", "club/"]];
  function cadre({ titre, sous = "", retour = null } = {}) {
    document.title = titre ? `${titre} · CVTT Vaires` : "CVTT Vaires";
    const haut = `<div class="essai">Version 2 à l'essai · <a href="${RACINE}../club/">revenir au site actuel</a></div>
      <header class="haut">
        ${retour ? `<a class="bouton-haut" href="${retour}" aria-label="Retour">${svg("retour")}</a>`
                 : `<a class="logo" href="${RACINE}" aria-label="Accueil"><img src="${RACINE}icones/icone-192.png" alt=""></a>`}
        <h1>${esc(titre || "CVTT Vaires")}<span class="sous">${esc(sous)}</span></h1>
        <button type="button" id="v2-chercher" aria-label="Rechercher">${svg("recherche")}</button>
        <button type="button" id="v2-reglages" aria-label="Réglages">${svg("reglages")}</button>
      </header>
      <nav class="onglets" aria-label="Rubriques">${ONGLETS.map(([id, nom, lien]) =>
        `<a href="${RACINE}${lien}" class="${id === PAGE ? "actif" : ""}" ${id === PAGE ? 'aria-current="page"' : ""}>${svg(id)}<span>${nom}</span>${id === "club" ? '<span class="pastille" id="v2-nouveautes" hidden></span>' : ""}</a>`).join("")}</nav>`;
    document.body.insertAdjacentHTML("afterbegin", haut);
    $("#v2-chercher").addEventListener("click", recherche);
    $("#v2-reglages").addEventListener("click", reglages);
    facultatif("club").then((c) => {
      const n = (c?.documents || []).filter((d) => estNouveau(d.date)).length;
      if (n) { const p = $("#v2-nouveautes"); p.textContent = n > 9 ? "9+" : n; p.hidden = false; p.title = `${n} nouveauté(s) depuis ta dernière visite`; }
    });
  }
  const titre = (t, sous = "") => { const h = $(".haut h1"); if (h) h.innerHTML = `${esc(t)}<span class="sous">${esc(sous)}</span>`; document.title = `${t} · CVTT Vaires`; };

  /* ---------- Fenêtres ---------- */
  function fenetre(titreF, html) {
    const v = document.createElement("div");
    v.className = "voile";
    v.innerHTML = `<div class="fenetre apparait" role="dialog" aria-modal="true" aria-label="${esc(titreF)}"><div class="titre"><h2>${esc(titreF)}</h2>
      <button class="fermer" type="button" aria-label="Fermer">✕</button></div>${html}</div>`;
    const fermer = () => { v.remove(); document.removeEventListener("keydown", touche); };
    const touche = (e) => { if (e.key === "Escape") fermer(); };
    v.addEventListener("click", (e) => { if (e.target === v || e.target.closest(".fermer")) fermer(); });
    document.addEventListener("keydown", touche);
    document.body.append(v);
    return { racine: v, fermer };
  }
  const sansAccent = (s) => String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
  async function recherche() {
    const f = fenetre("Rechercher", `<input class="champ" type="search" id="v2-q" placeholder="Joueur, club, équipe, page…" autocomplete="off">
      <div id="v2-res" class="pile" style="margin-top:12px"></div>`);
    const q = $("#v2-q", f.racine), res = $("#v2-res", f.racine);
    q.focus();
    res.innerHTML = '<p class="petit">Chargement…</p>';
    const [eq, js, club, dep] = await Promise.all([equipes(), joueurs(), facultatif("club"), facultatif("departement")]);
    const index = [];
    for (const j of js) index.push({ t: j.nomComplet, s: `Joueur de Vaires · ${nombre(j.virtuels ?? j.officiels)} pts`, l: `${RACINE}joueurs/#${j.id}`, k: "joueurs" });
    for (const t of eq) index.push({ t: t.nom, s: `${COMPET[t.comp].nom} · ${t.division || ""}`, l: `${RACINE}equipes/#${t.cle}`, k: "equipes" });
    const vus = new Set();
    for (const r of rencontres(eq)) if (r.adversaire && !vus.has(r.equipe.cle + r.adversaire)) {
      vus.add(r.equipe.cle + r.adversaire);
      index.push({ t: r.adversaire, s: `Adversaire de ${r.equipe.nom} (${COMPET[r.equipe.comp].court}) · J${r.journee} ${dateCourte(r.date)}`, l: lienRencontre(r), k: "equipes" });
    }
    for (const d of club?.documents || []) if (d.type !== "image") index.push({ t: d.titre, s: "Page du site", l: `${RACINE}club/#doc/${encodeURIComponent(d.fichier)}`, k: "club" });
    for (const c of dep?.clubs || []) {  // clubs et joueurs du 77
      index.push({ t: joli(c.nom), s: `Club du 77 · ${c.joueurs.filter((j) => !j[3]).length} joueurs`, l: `${RACINE}77/#club/${c.numero}`, k: "equipes" });
      for (const j of c.joueurs) if (!j[3] && !c.vaires) index.push({ t: joli(j[4]), s: `${joli(c.nom)} · ${j[0]} pts`, l: `${RACINE}77/#joueurs/${encodeURIComponent(j[4])}`, k: "joueurs" });
    }
    const afficher = () => {
      const m = sansAccent(q.value.trim());
      if (m.length < 2) { res.innerHTML = '<p class="petit">Tape au moins deux lettres.</p>'; return; }
      const trouves = index.filter((x) => sansAccent(x.t).includes(m)).slice(0, 30);
      res.innerHTML = trouves.length ? `<div class="liste">${trouves.map((x) => `<a href="${x.l}">${svg(x.k)}<span class="grow"><span class="nom">${esc(x.t)}</span>
        <span class="petit" style="display:block">${esc(x.s)}</span></span></a>`).join("")}</div>` : '<p class="vide">Rien trouvé.</p>';
    };
    q.addEventListener("input", afficher);
    res.addEventListener("click", (e) => { if (e.target.closest("a")) f.fermer(); });
    afficher();
  }
  async function reglages() {
    const js = await joueurs().catch(() => []);
    const choix = (nom, valeurs, actuelle) => valeurs.map(([v, t]) => `<option value="${v}" ${v === (actuelle || "") ? "selected" : ""}>${t}</option>`).join("");
    const f = fenetre("Réglages", `
      <label class="reglage"><span>C'est moi (« Mon espace » à l'accueil)</span><select class="champ" id="r-moi"><option value="">— Personne —</option>
        ${js.slice().sort((a, b) => a.nomComplet.localeCompare(b.nomComplet, "fr")).map((j) => `<option value="${esc(j.id)}" ${j.id === moi() ? "selected" : ""}>${esc(j.nomComplet)}</option>`).join("")}</select>
        <span class="petit">Gardé seulement sur cet appareil : rien n'est envoyé.</span></label>
      <label class="reglage"><span>Taille du texte</span><select class="champ" id="r-taille">${choix("taille", [["", "Normale"], ["grand", "Grande"], ["tres-grand", "Très grande"]], lire(R.taille))}</select></label>
      <label class="reglage"><span>Apparence</span><select class="champ" id="r-theme">${choix("theme", [["", "Comme le téléphone"], ["clair", "Claire"], ["sombre", "Sombre"]], lire(R.theme))}</select></label>
      <label class="reglage" style="grid-template-columns:auto 1fr;align-items:center"><input type="checkbox" id="r-admin" ${lire(R.admin) ? "checked" : ""}>
        <span>Mode administrateur (mise à jour du site, /lundi/, /mardi/, statistiques)</span></label>
      <div class="boutons" style="margin-top:16px"><a class="bouton second" href="${RACINE}../club/">Site actuel</a><button class="bouton second" type="button" id="r-sortir">Se déconnecter</button></div>
      <p class="petit">Version ${esc(VERSION)} · données du ${MAJ ? esc(dateLongue(MAJ)) + " à " + esc(MAJ.slice(11, 16)) : "?"}</p>`);
    const r = f.racine;
    $("#r-moi", r).addEventListener("change", (e) => { ecrire(R.moi, e.target.value || null); location.reload(); });
    $("#r-taille", r).addEventListener("change", (e) => { ecrire(R.taille, e.target.value || null); appliquer(); });
    $("#r-theme", r).addEventListener("change", (e) => { ecrire(R.theme, e.target.value || null); appliquer(); });
    $("#r-admin", r).addEventListener("change", (e) => { ecrire(R.admin, e.target.checked ? "1" : null); location.reload(); });
    $("#r-sortir", r).addEventListener("click", () => { ecrire(CLE, null); ecrire(CLE, null, sessionStorage); location.reload(); });
  }

  /* ---------- Connexion (mot de passe du club) ---------- */
  async function connexion() {
    const c = lire(CLE) || lire(CLE, sessionStorage);
    if (c) {
      try { cle = octets(c); await verifier(cle); return; } catch (e) { cle = null; }
    }
    document.body.innerHTML = `<div class="connexion"><form id="v2-connexion"><img src="${RACINE}icones/icone-192.png" alt="">
      <h1>CVTT Vaires</h1><p>Version 2 du site, à l'essai. Entre le mot de passe du club.</p>
      <input class="champ" type="password" id="v2-mdp" autocomplete="current-password" placeholder="Mot de passe du club" required>
      <label><input type="checkbox" id="v2-retenir" checked> Se souvenir sur cet appareil</label>
      <button class="bouton" id="v2-entrer">Entrer</button><p class="erreur" id="v2-erreur" role="alert"></p></form></div>`;
    $("#v2-mdp").focus();
    await new Promise((fini) => $("#v2-connexion").addEventListener("submit", async (e) => {
      e.preventDefault();
      const b = $("#v2-entrer"); b.disabled = true; b.textContent = "Vérification…"; $("#v2-erreur").textContent = "";
      try {
        const k = await deriver($("#v2-mdp").value);
        await verifier(k);
        cle = k;
        ecrire(CLE, b64(k), $("#v2-retenir").checked ? localStorage : sessionStorage);
        document.body.innerHTML = "";
        fini();
      } catch (err) {
        $("#v2-erreur").textContent = "Mot de passe incorrect.";
        b.disabled = false; b.textContent = "Entrer";
      }
    }));
  }
  async function verifier(k) {
    const t = new TextDecoder().decode(await ouvrir(await brut(`${RACINE}donnees/verif.chiffre`), k));
    if (t !== "cvtt-vaires-club") throw new Error("vérification");
  }

  /* ---------- Démarrage d'une page ---------- */
  async function demarrer(options, rendu) {
    if ("serviceWorker" in navigator && location.protocol === "https:") navigator.serviceWorker.register(`${RACINE}sw.js`, { scope: RACINE }).catch(() => {});
    const corps = document.body.innerHTML;
    await connexion();
    if (!document.body.innerHTML.trim()) document.body.innerHTML = corps;
    cadre(options);
    try { await rendu(); }
    catch (e) {
      console.error(e);
      const m = $("main");
      if (m) m.insertAdjacentHTML("afterbegin", `<div class="carte" style="border-color:var(--perdu)"><b>Une partie de la page n'a pas pu s'afficher.</b>
        <p class="petit">${esc(e.message)} · <a href="${RACINE}../club/">ouvrir le site actuel</a></p></div>`);
    }
  }

  /* ---------- Export vers l'agenda du téléphone (.ics, fabriqué dans le navigateur) ---------- */
  function ics(liste, nomFichier) {
    const echap = (s) => String(s || "").replace(/[\\;,]/g, (c) => "\\" + c).replace(/\n/g, "\\n");
    const lignes = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//CVTT Vaires//v2//FR", "CALSCALE:GREGORIAN", "X-WR-CALNAME:CVTT Vaires"];
    for (const r of liste) {
      if (r.exempt || !r.date) continue;
      const jour = r.date.replace(/-/g, ""), h = (r.heure || "").match(/^(\d{1,2}):(\d{2})/);
      const lieu = salle(r);
      lignes.push("BEGIN:VEVENT", `UID:${r.equipe.cle}-${r.journee}-${jour}@cvtt-vaires`, `DTSTAMP:${new Date().toISOString().replace(/[-:]/g, "").slice(0, 15)}Z`);
      if (h) {
        const debut = `${jour}T${h[1].padStart(2, "0")}${h[2]}00`, fin = new Date(enDate(r.date).getTime() + (Number(h[1]) * 60 + Number(h[2]) + 180) * 60e3);
        lignes.push(`DTSTART;TZID=Europe/Paris:${debut}`, `DTEND;TZID=Europe/Paris:${iso(fin).replace(/-/g, "")}T${String(fin.getHours()).padStart(2, "0")}${String(fin.getMinutes()).padStart(2, "0")}00`);
      } else lignes.push(`DTSTART;VALUE=DATE:${jour}`);
      lignes.push(`SUMMARY:${echap(`${r.equipe.nom} ${r.domicile ? "reçoit" : "chez"} ${r.adversaire} (${COMPET[r.equipe.comp].court} J${r.journee})`)}`);
      if (lieu) lignes.push(`LOCATION:${echap([lieu.nom, lieu.adresse].filter(Boolean).join(", "))}`);
      lignes.push("END:VEVENT");
    }
    lignes.push("END:VCALENDAR");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([lignes.join("\r\n")], { type: "text/calendar;charset=utf-8" }));
    a.download = nomFichier;
    document.body.append(a); a.click(); a.remove();
  }

  /* Qui peut jouer dans une équipe adverse (analyse de brûlage du site, brulage.py) : comme la fiche de rencontre du
     site actuel (03/12/2026, la v2 est le miroir de la v1) : composition probable, autres habitués, renforts possibles,
     peuvent monter, brûlés, pas encore joué. Les deux dernières listes, souvent longues, sont repliées. */
  function analyse(club, a, journee) {
    const parId = Object.fromEntries((club.joueurs || []).map((j) => [j.id, j]));
    const nomJ = (j) => `${j.prenom || ""} ${j.nom || ""}`.trim();
    const pts = (j) => j.points_mensuels ?? j.points ?? (j.classement ? j.classement * 100 : null);
    const ligne = (id, note) => {
      const j = parId[id];
      return j ? `<div><span class="nom">${esc(nomJ(j))}${note ? ` <span class="petit">· ${note}</span>` : ""}</span><b>${pts(j) ?? "–"}</b></div>` : "";
    };
    const bloc = (titre, items, vide, note, replie) => {
      const lignes = items.map((x) => ligne(x.id ?? x, note ? note(x) : "")).join("");
      const corps = `<div class="liste compo">${lignes || `<div class="petit">${vide}</div>`}</div>`;
      return replie && lignes ? `<details style="margin-top:12px"><summary class="petit"><b>${titre}</b> (${items.length})</summary><div style="margin-top:8px">${corps}</div></details>`
        : `<p class="petit" style="margin:12px 2px 6px"><b>${titre}</b></p>${corps}`;
    };
    const N = a.numero;
    const raison = (x) => /^\d+ matchs/.test(x.raison || "") ? `éq. ${x.equipes.join(" + ")}` : `déjà joué la J${journee}`;
    return bloc("Composition probable (estimation)", a.probable || [], "Pas encore d'indice.")
      + ((a.autres_habitues || []).length ? bloc(`Aussi alignés en équipe ${N}`, a.autres_habitues, "",
          (id) => `${((a.habitues || []).find((h) => h.id === id) || {}).nb || 1}× en ${N}`) : "")
      + bloc("Renforts possibles", a.renforts || [], "Aucun joueur d'une équipe plus forte n'est disponible.",
          (x) => `a joué en ${x.equipes.join(", ")}${x.dans_equipe ? ` et ${x.dans_equipe}× en ${N}` : ""}${x.j1_plus_forte ? " · J1" : ""}`)
      + ((a.montees || []).length ? bloc(`Peuvent monter des équipes du dessous${a.montees.length > 5 ? ` (5 mieux classés sur ${a.montees.length})` : ""}`,
          a.montees.slice(0, 5), "", (x) => `joue en ${x.equipes.join(", ")}`) : "")
      + bloc(a.seuil >= 3 ? "Brûlés (un seul par groupe de 3)" : "Brûlés / indisponibles", a.brules || [], "Aucun joueur brûlé pour cette équipe.", raison, true)
      + bloc("Pas encore joué cette phase", a.non_alignes || [], "Tous les joueurs ont déjà joué.", null, true)
      + (a.regle_j2 ? '<p class="petit" style="margin:10px 2px 0"><b>Règle de la J2 :</b> un seul des joueurs marqués « J1 » peut jouer (ils ont joué la J1 dans une équipe plus forte).</p>' : "")
      + `<p class="petit" style="margin:10px 2px 0">Équipes de ${a.taille} joueurs. Brûlage calculé avec les matchs joués avant le ${esc(dateCourte(a.date || ""))}.</p>`;
  }

  /* Autres rencontres de la poule (03/12/2026, comme la carte « Prochaine journée de la poule » du site actuel) :
     prochaine rencontre de chaque autre équipe (données « autres » de la page adversaires) ; prochaine(t, libellé) :
     celle d'une équipe. */
  const autresPoule = (t) => (t.brut && t.brut.autres) || [];
  const prochaineDe = (t, libelle) => autresPoule(t).find((x) => x.domicile.libelle === libelle || x.exterieur.libelle === libelle) || null;
  function journeePoule(t) {
    const autres = autresPoule(t);
    if (!autres.length) return "";
    const j = Math.min(...autres.map((x) => x.journee)), liste = autres.filter((x) => x.journee === j);
    const place = (lib) => { const l = (t.classement || []).find((c) => c.libelle === lib); return l && l.rang != null ? ` <span class="petit">${l.rang === 1 ? "1er" : l.rang + "e"} · ${l.points ?? 0} pts</span>` : ""; };
    const cote = (x, c) => {
      const club = t.source.clubs?.[c.club];
      return `<div class="section"><h2 style="font-size:1rem">${esc(joli(c.libelle))}${place(c.libelle)}</h2></div>`
        + (club && c.analyse ? analyse(club, c.analyse, x.journee) : '<p class="petit">Club non suivi : pas de données.</p>');
    };
    return `<div class="section"><h2>Prochaine journée de la poule</h2><span class="petit">J${j} · ${esc(dateCourte(liste[0].date))}</span></div>
      <p class="petit" style="margin:0 2px 8px">Les autres rencontres et, pour chaque équipe, qui peut jouer : composition probable, renforts venus d'une équipe plus forte, brûlés.</p>
      <div class="pile">${liste.map((x) => `<details class="carte"><summary><b>${esc(joli(x.domicile.libelle))}</b> reçoit <b>${esc(joli(x.exterieur.libelle))}</b>
        <span class="petit">· ${esc(dateCourte(x.date))}${x.heure ? " " + esc(heure(x.heure)) : ""} · renforts possibles : ${x.domicile.analyse ? x.domicile.analyse.renforts.length : "?"} / ${x.exterieur.analyse ? x.exterieur.analyse.renforts.length : "?"}</span></summary>
        ${cote(x, x.domicile)}${cote(x, x.exterieur)}</details>`).join("")}</div>`;
  }

  /* ---------- Fiche du club adverse, comme le site actuel (03/12/2026, la v2 est le miroir de la v1) ----------
     Placement des joueurs sur les lettres de la feuille, effectif (officiel, phase, mensuel, meilleur classement, hors
     championnat, équipe jouée à chaque journée, statut pour cette rencontre, tri), qui a joué dans quelle équipe. */
  const ptsC = (j) => j.points_mensuels ?? j.points ?? 0;
  const cltC = (j) => { const p = j.points ?? j.points_mensuels; return j.classement ?? (p == null ? "—" : Math.max(5, Math.floor(p / 100))); };
  const nomC = (j) => `${j.nom || ""} ${j.prenom || ""}`.trim();
  const signeC = (x) => (Math.round(x) > 0 ? "+" : Math.round(x) < 0 ? "−" : "±") + Math.abs(Math.round(x));
  const couleurC = (x) => (Math.round(x) > 0 ? "var(--gagne)" : Math.round(x) < 0 ? "var(--perdu)" : "inherit");
  function formeTitreC(f) {
    const s = (n, mot) => `${n} ${mot}${n > 1 ? "s" : ""}`;
    return `Depuis le début de la phase, toutes compétitions : ${s(f.v, "victoire")}, ${s(f.d, "défaite")}, ${signeC(f.points)} points`
      + (f.virtuels != null ? ` (${Math.round(f.virtuels)} points virtuels)` : "")
      + (f.competitions || []).map((c) => `\n${c.nom} : ${c.v}/${c.v + c.d}, ${signeC(c.points)} pts`).join("")
      + (f.derniere ? `\nDernière partie : ${dateCourte(f.derniere)}` : "");
  }
  function formeC(j) {
    const f = j.forme;
    if (f === undefined) return "";
    if (f === null) return '<span class="petit">non lue</span>';
    if (!(f.v + f.d)) return '<span class="petit">aucune partie</span>';
    return `<span title="${esc(formeTitreC(f))}">${f.v}/${f.v + f.d} <b style="color:${couleurC(f.points)}">${signeC(f.points)}</b></span>${f.virtuels != null ? ` <span class="petit">${Math.round(f.virtuels)}</span>` : ""}`;
  }
  const horsC = (j) => ((j.forme || {}).competitions || []).filter((c) => c.nom !== "Championnat")
    .map((c) => `<span class="puce" title="${esc(c.nom)} : ${c.v} V, ${c.d} D, ${signeC(c.points)} pts">${esc(c.nom.length > 20 ? c.nom.slice(0, 19) + "…" : c.nom)} ${c.v}/${c.v + c.d} ${signeC(c.points)}</span>`).join(" ");
  function meilleurC(j) {
    const m = j.meilleur;
    if (!m) return "—";
    const val = esc(m.classement ?? Math.max(5, Math.floor((m.points || 0) / 100)));
    return `${m.points && ptsC(j) && m.points - ptsC(j) >= 200 ? `<b style="color:var(--or)" title="${m.points} pts, nettement au-dessus du classement actuel">${val}</b>` : val}${m.annee ? ` <span class="petit">(${esc(m.annee)})</span>` : ""}`;
  }
  function statutC(j, a, r) {
    if (r.score && r.composition_adverse) return r.composition_adverse.includes(j.id) ? "a joué" : "";
    if (!a) return "";
    const b = (a.brules || []).find((x) => x.id === j.id);
    if (b) return `<span style="color:var(--perdu)" title="${esc(b.raison || "")}">${/^\d+ matchs/.test(b.raison || "") ? "brûlé" : "indisponible"}</span>`;
    if ((a.probable || []).includes(j.id)) return "<b>probable</b>";
    if ((a.renforts || []).some((x) => x.id === j.id)) return '<span style="color:var(--nul)">renfort possible</span>';
    if ((a.habitues || []).some((x) => x.id === j.id)) return "habitué";
    if ((a.remplacants || []).some((x) => x.id === j.id)) return "équipe plus faible";
    return "qualifié";
  }
  const TRIS_C = { points: (j) => -ptsC(j), forme: (j) => (j.forme && j.forme.v + j.forme.d ? -j.forme.points : Infinity),
                   parties: (j) => -(j.forme ? j.forme.v + j.forme.d : -1) };
  const EFFECTIFS_C = {};
  let triC = "points";
  const ecartC = (d) => (Math.abs(d) < 1 ? "" : ` <span class="petit" style="color:${d > 0 ? "var(--gagne)" : "var(--perdu)"}">${d > 0 ? "+" : ""}${Math.round(d)}</span>`);
  function noteListeC(club) {
    if (!club.date_effectif) return "";
    const jours = Math.floor((new Date(MAJ.length > 9 && !MAJ.startsWith("__") ? MAJ : Date.now()) - new Date(club.date_effectif)) / 864e5);
    const nb = (club.joueurs || []).filter((j) => j.nouveau).length;
    const nouveaux = club.reference_nouveaux
      ? ` ${nb ? `<b>${nb} nouveau${nb > 1 ? "x" : ""}</b> (inscrit${nb > 1 ? "s" : ""} ou réinscrit${nb > 1 ? "s" : ""})` : "Aucun nouvel inscrit"} depuis la liste du ${esc(dateCourte(club.reference_nouveaux.slice(0, 10)))}.` : "";
    return jours > 10
      ? `Liste des licenciés du ${esc(dateCourte(club.date_effectif.slice(0, 10)))} (il y a ${jours} jours) : les inscriptions plus récentes n'y figurent pas.${nouveaux} `
      : `Liste des licenciés du ${esc(dateCourte(club.date_effectif.slice(0, 10)))}.${nouveaux} `;
  }
  document.addEventListener("click", (ev) => {
    const b = ev.target.closest && ev.target.closest("[data-tri-effectif]");
    if (!b) return;
    const [cle, tri] = b.dataset.triEffectif.split("|");
    const corps = document.getElementById(cle);
    triC = tri;
    if (corps && EFFECTIFS_C[cle]) corps.innerHTML = EFFECTIFS_C[cle](tri);
    b.parentElement.querySelectorAll("button").forEach((x) => x.classList.toggle("actif", x === b));
  });
  /* Vérification des résultats (comme la vue « Vérification » du site actuel) : les résultats de chaque journée jouée
     ont-ils tous été récupérés, pour les poules de Vaires et toutes les équipes des clubs adverses ? */
  const plageC = (ds) => (ds && ds.length ? dateCourte(ds[0]) + (ds[ds.length - 1] !== ds[0] ? " – " + dateCourte(ds[ds.length - 1]) : "") : "");
  function noteVerifClubC(verif, numero) {
    const c = verif && (verif.clubs || []).find((x) => x.numero === numero);
    if (!c || (c.complet && !c.erreur)) return "";
    const ms = c.journees.flatMap((j) => j.manquantes);
    return `<p class="petit" style="margin:0 2px 6px;color:var(--perdu)">⚠ ${c.erreur ? esc(c.erreur) : `Résultats manquants pour ce club : ${ms.map((m) => `${esc(m.equipe)} (J${m.journee}, ${esc(m.libelle)})`).join(", ")}`}. Brûlages et compositions peut-être incomplets.</p>`;
  }
  function verification(verif, numeroClub) {
    if (!verif || !verif.clubs) return "";
    const nbManquants = verif.clubs.reduce((n, c) => n + c.manquantes + (c.erreur ? 1 : 0), 0);
    const n = verif.journees.reduce((s, j) => s + j.attendues, 0);
    const vues = new Map();
    for (const c of verif.clubs) for (const j of c.journees) for (const m of j.manquantes) vues.set(`${m.journee}|${m.domicile}|${m.exterieur}`, m);
    const ms = [...vues.values()].sort((a, b) => a.journee - b.journee || (a.date || "").localeCompare(b.date || ""));
    const js = [...new Set(verif.clubs.flatMap((c) => c.journees.map((j) => j.journee)))].sort((a, b) => a - b);
    const badge = (ok, txt, titre) => `<span class="puce" style="background:${ok ? "var(--gagne-fond)" : "var(--perdu-fond)"};color:${ok ? "var(--gagne)" : "var(--perdu)"}"${titre ? ` title="${esc(titre)}"` : ""}>${txt}</span>`;
    const cellule = (c, jn) => {
      const j = c.journees.find((x) => x.journee === jn);
      if (!j) return '<td class="petit">—</td>';
      const titre = [j.exemptes ? `${j.exemptes} exempte(s)` : "", j.du_jour ? `${j.du_jour} jouée(s) aujourd'hui` : "", ...j.manquantes.map((m) => `${m.equipe} : ${m.libelle}`)].filter(Boolean).join(" · ");
      return `<td${j.manquantes.length ? ' style="white-space:normal;min-width:140px"' : ""}>${badge(!j.manquantes.length, `${j.completes}/${j.attendues + j.du_jour}`, titre)}${j.manquantes.length ? `<br><span class="petit">${esc(j.manquantes.map((m) => `${m.equipe} : ${m.libelle}`).join(" · "))}</span>` : ""}</td>`;
    };
    const bandeau = nbManquants
      ? `<p style="margin:0;color:var(--perdu)">⚠ <b>${nbManquants} résultat(s) manquant(s)</b> : brûlages et compositions probables peut-être incomplets. Relancer plus tard (résultats saisis en général sous 48 h).</p>`
      : `<p style="margin:0;color:var(--gagne)">✓ Tous les résultats des journées jouées ont été récupérés (${verif.clubs.length} clubs, ${n} rencontres).</p>`;
    const liste = ms.length ? `<h3 style="margin:12px 0 6px">Résultats manquants (${ms.length})</h3><div class="defile"><table class="tableau"><thead><tr><th>J</th><th>Date</th><th>Rencontre</th><th>Division</th><th>État</th></tr></thead><tbody>
      ${ms.map((m) => `<tr><td>J${m.journee}</td><td>${esc(dateCourte(m.date))}</td><td style="white-space:normal">${esc(m.domicile)} – ${esc(m.exterieur)}</td><td>${esc(m.division)}</td><td>${badge(false, esc(m.libelle))}</td></tr>`).join("")}</tbody></table></div>` : "";
    const parJournee = `<h3 style="margin:12px 0 6px">Par journée</h3><div class="defile"><table class="tableau"><thead><tr><th>Journée</th><th>Dates</th><th class="n">Complètes</th><th>État</th></tr></thead><tbody>
      ${verif.journees.map((j) => { const k = j.attendues - j.completes; return `<tr><td>J${j.journee}</td><td>${plageC(j.dates)}</td><td class="n">${j.completes}/${j.attendues}</td><td>${k ? badge(false, `${k} manquante(s)`) : badge(true, "complet")}${j.du_jour ? ` <span class="petit">${j.du_jour} jouée(s) aujourd'hui</span>` : ""}</td></tr>`; }).join("")}</tbody></table></div>
      <p class="petit">Toutes les rencontres des poules de Vaires et de toutes les équipes des clubs adverses (dans le championnat où ils rencontrent Vaires). Complète = score et feuille de match (compositions) saisis.</p>`;
    const parClub = `<h3 style="margin:12px 0 6px">Par club — équipes au résultat complet / équipes qui ont joué</h3><div class="defile"><table class="tableau"><thead><tr><th>Club</th><th class="n">Équipes</th>${js.map((jn) => `<th>J${jn}</th>`).join("")}</tr></thead><tbody>
      ${verif.clubs.map((c) => `<tr${c.numero === numeroClub ? ' style="font-weight:700"' : ""}><td style="white-space:normal">${esc(joli(c.nom))}${c.erreur ? `<br>${badge(false, esc(c.erreur))}` : ""}</td><td class="n">${c.equipes}</td>${js.map((jn) => cellule(c, jn)).join("")}</tr>`).join("")}</tbody></table></div>
      <p class="petit">Les équipes exemptes ne sont pas comptées. Survole une case pour le détail (les résultats manquants sont écrits sous la case).</p>`;
    return `<div class="carte" style="margin-top:14px">${bandeau}<details style="margin-top:8px"${nbManquants ? " open" : ""}><summary class="petit"><b>Vérification des données</b> : détail par journée et par club</summary>${liste}${parJournee}${parClub}</details></div>`;
  }
  function effectif(club, ch, a, N, r, verif) {
    const tous = (club.joueurs || []).filter((j) => ch !== "F" || j.sexe === "F" || j.sexe == null);
    const actifs = tous.filter((j) => j.renouvele !== false), anciens = tous.filter((j) => j.renouvele === false).sort((x, y) => ptsC(y) - ptsC(x));
    const avecForme = tous.some((j) => j.forme !== undefined), parcours = club.parcours || {};
    const equipes = (club.equipes || []).filter((e) => e.championnat === ch);
    const maxJ = Math.max(1, ...equipes.flatMap((e) => (e.compositions || []).map((c) => c.journee || 1)));
    const js = Array.from({ length: maxJ }, (_, i) => i + 1);
    const couleurEq = (n) => (N == null ? "inherit" : n < N ? "var(--perdu)" : n === N ? "var(--accent)" : "var(--doux)");
    const cellule = (j, jn) => ((((parcours[j.id] || {})[ch] || {}).matchs) || []).filter((m) => m.j === jn)
      .map((m) => `<b style="color:${couleurEq(m.n)}" title="Équipe ${m.n}">${m.n}</b>`).join(" ");
    const ligne = (j, statut) => `<tr><td style="white-space:normal">${esc(nomC(j))}${j.sexe === "F" && ch !== "F" ? " <span class=\"petit\">F</span>" : ""}${j.nouveau ? ' <span class="puce" style="background:var(--gagne-fond);color:var(--gagne)" title="inscrit ou réinscrit depuis la liste précédente de son club">nouveau</span>' : ""}</td>
      <td title="${esc(j.categorie_long ?? "")}">${esc(j.categorie ?? "")}</td><td class="n">${cltC(j)}${j.points != null ? ` <span class="petit">/ ${j.points}</span>` : ""}</td>
      ${avecForme ? `<td>${formeC(j)}</td>` : ""}<td class="n">${j.points_mensuels ?? "—"}${j.points_mensuels && j.points ? ecartC(j.points_mensuels - j.points) : ""}</td><td>${meilleurC(j)}</td>
      ${avecForme ? `<td>${horsC(j)}</td>` : ""}${js.map((jn) => `<td>${cellule(j, jn)}</td>`).join("")}${statut ? `<td>${statutC(j, a, r)}</td>` : ""}</tr>`;
    const entete = (statut) => `<thead><tr><th>Joueur</th><th>Cat.</th><th class="n">Officiel</th>${avecForme ? '<th title="Victoires sur parties jouées et points gagnés ou perdus depuis le début de la phase, toutes compétitions ; en petit : points virtuels">Phase</th>' : ""}<th class="n">Mensuel</th>
      <th>Meilleur (année)</th>${avecForme ? "<th>Hors championnat</th>" : ""}${js.map((jn) => `<th>J${jn}</th>`).join("")}${statut && N != null ? `<th>Pour l'équipe ${N}</th>` : statut ? "<th>Statut</th>" : ""}</tr></thead>`;
    const cle = `eff-${club.numero}-${ch}-${r.journee}`;
    EFFECTIFS_C[cle] = (t) => actifs.slice().sort((x, y) => TRIS_C[t](x) - TRIS_C[t](y) || ptsC(y) - ptsC(x)).map((j) => ligne(j, true)).join("");
    const tri = avecForme && TRIS_C[triC] ? triC : "points";
    const tris = avecForme ? `<nav class="segments" style="margin:6px 0">${Object.keys(TRIS_C).map((x) => `<button type="button" data-tri-effectif="${cle}|${x}" class="${x === tri ? "actif" : ""}">${{ points: "Points", forme: "Forme (points gagnés)", parties: "Parties jouées" }[x]}</button>`).join("")}</nav>` : "";
    const partiel = club.effectif_complet === false ? `<p class="petit" style="margin:0 2px 6px;color:var(--perdu)">Effectif limité aux joueurs déjà alignés cette phase : pingpocket.fr (effectifs complets, catégories, meilleur classement) n'a pas répondu lors de la mise à jour.</p>` : "";
    const legende = N != null ? `J1, J2… : numéro de l'équipe dans laquelle le joueur a joué — <b style="color:var(--perdu)">rouge</b> = équipe plus forte que la ${N}, <b style="color:var(--accent)">couleur du site</b> = équipe ${N}, <b style="color:var(--doux)">gris</b> = équipe plus faible.` : "J1, J2… : numéro de l'équipe dans laquelle le joueur a joué.";
    return `${noteVerifClubC(verif, club.numero)}<p class="petit" style="margin:0 2px 4px">${actifs.length} ${ch === "F" ? "joueuses" : "joueurs"}. ${noteListeC(club)}</p>${partiel}
      <p class="petit" style="margin:0 2px 6px">${legende}
      ${avecForme ? " Phase : victoires sur parties jouées (12/12 = 12 gagnées sur 12) et points gagnés ou perdus depuis le début de la phase dans toutes les compétitions (championnat, critérium fédéral, tournois…), comme le classement virtuel de Vaires ; en petit, les points virtuels. Hors championnat : les compétitions individuelles jouées. Lu pour les joueurs déjà alignés et les licenciés à plus de 500 points." : ""}</p>${tris}
      <div class="carte defile" style="padding:6px 4px"><table class="tableau">${entete(true)}<tbody id="${cle}">${EFFECTIFS_C[cle](tri)}</tbody></table></div>
      ${anciens.length ? `<details style="margin-top:8px"><summary class="petit">Pas encore renouvelés (${anciens.length})</summary>
        <div class="carte defile" style="padding:6px 4px;margin-top:6px"><table class="tableau">${entete(false)}<tbody>${anciens.map((j) => ligne(j, false)).join("")}</tbody></table></div></details>` : ""}`;
  }
  function placements(p, club, r, adv) {
    if (!p || !p.rencontres || !p.rencontres.length) return "";
    const idx = Object.fromEntries((club.joueurs || []).map((j) => [j.id, j])), L = p.libelles;
    const nomP = (id) => (idx[id] ? esc(nomC(idx[id])) : esc(id));
    const lignes = p.rencontres.map((x) => `<tr><td style="white-space:normal">J${x.journee} · ${x.domicile ? "reçoit" : "à"} ${esc(joli(x.contre || "?"))}${x.par_points === false ? ' <span class="petit">· hors ordre des points</span>' : ""}</td>`
      + x.places.map((id, i) => `<td>${id ? `${nomP(id)}${x.points[i] ? ` <span class="petit">${x.points[i]}</span>` : ""}` : "—"}</td>`).join("") + "</tr>").join("");
    const joueurs = Object.entries(p.joueurs).map(([id, n]) => ({ id, n, total: n.reduce((s, v) => s + v, 0) }))
      .sort((a, b) => Math.max(...b.n) - Math.max(...a.n) || a.n.indexOf(Math.max(...a.n)) - b.n.indexOf(Math.max(...b.n))
        || ptsC(idx[b.id] || {}) - ptsC(idx[a.id] || {}));
    const recap = joueurs.map((j) => `<tr><td style="white-space:normal">${nomP(j.id)}${idx[j.id] && ptsC(idx[j.id]) ? ` <span class="petit">${ptsC(idx[j.id])}</span>` : ""}</td>${j.n.map((v) => `<td class="n">${v ? (v === Math.max(...j.n) ? `<b>${v}</b>` : v) : ""}</td>`).join("")}<td class="n">${j.total}</td></tr>`).join("");
    const lettres = r.domicile ? (p.format === 4 ? "W, X, Y, Z" : "X, Y, Z") : (p.format === 4 ? "A, B, C, D" : "A, B, C");
    const regle = p.format === 4
      ? "Ordre des parties : AW BX CY DZ AX BW DY CZ, deux doubles, AY CW DX BZ. Chaque joueur dispute 3 simples et ne rencontre jamais une position adverse : <b>A ne joue pas Z, B pas Y, C pas X, D pas W</b>."
      : "À trois joueurs (AX BY CZ BX, double, AZ CY BZ CX AY), chacun rencontre les trois adversaires : le placement ne change que l'ordre des parties.";
    return `<div class="section"><h2>Placement des joueurs de ${esc(adv)}</h2><span class="petit">rencontres jouées</span></div>
      <div class="carte defile" style="padding:6px 4px"><table class="tableau"><thead><tr><th>Rencontre</th>${L.map((l) => `<th>${l}</th>`).join("")}</tr></thead><tbody>${lignes}</tbody></table></div>
      <div class="carte defile" style="padding:6px 4px;margin-top:8px"><table class="tableau"><thead><tr><th>Joueur</th>${L.map((l) => `<th class="n">${l}</th>`).join("")}<th class="n">Matchs</th></tr></thead><tbody>${recap}</tbody></table></div>
      <p class="petit" style="margin:6px 2px 0">Une position a deux lettres : A, B, C, D pour l'équipe qui reçoit, ${p.format === 4 ? "W, X, Y, Z" : "X, Y, Z"} pour l'équipe qui se déplace.
        Pour cette rencontre, ${esc(adv)} aura les lettres ${lettres}. ${regle}
        ${p.avec_points ? `Placés dans l'ordre de leurs points (le mieux classé en ${L[0]}) : ${p.par_points} rencontre(s) sur ${p.avec_points}.` : ""} Points : ceux de la feuille de match.</p>`;
  }
  /* Paris, jeunes (comme gabarit_championnat.html) : pas de colonnes J1, J2… (pas de brûlage par journée lu ici) mais l'équipe
     de France où chacun a joué ; jeunes : seulement les catégories qui peuvent jouer, licences loisir signalées. */
  const TRIS_P = { points: TRIS_C.points, meilleur: (j) => -((j.meilleur || {}).points || 0), forme: TRIS_C.forme, parties: TRIS_C.parties };
  const NOMS_P = { points: "Points", meilleur: "Meilleur classement", forme: "Forme (points gagnés)", parties: "Parties jouées" };
  function peutJouerC(j, e) {
    if (!e || !e.categories) return true;
    const m = /^([A-Z])\d*$/.exec((j.categorie || "").replace(/\s/g, ""));
    return !!m && e.categories.includes(m[1]);
  }
  function equipesFranceC(club) {
    const res = {};
    for (const eq of club.equipes || []) for (const c of eq.compositions || []) for (const id of c.joueurs || []) {
      const k = `${eq.numero ?? "?"}${eq.championnat === "F" ? " F" : ""}`, par = (res[id] ||= {});
      par[k] = (par[k] || 0) + 1;
    }
    return res;
  }
  function effectifChampionnat(club, e, noms) {
    const tous = (club.joueurs || []).filter((j) => peutJouerC(j, e));
    const actifs = tous.filter((j) => j.renouvele !== false), anciens = tous.filter((j) => j.renouvele === false).sort((x, y) => ptsC(y) - ptsC(x));
    const avecForme = tous.some((j) => j.forme !== undefined), fr = equipesFranceC(club), avecFrance = Object.keys(fr).length > 0;
    const celFr = (x) => (x ? Object.entries(x).sort((a, b) => b[1] - a[1]).map(([k, n]) => `<b title="Équipe ${esc(k)} du club en championnat de France : ${n} rencontre${n > 1 ? "s" : ""}">${esc(k)}</b><span class="petit">×${n}</span>`).join(" ") : "");
    const ligne = (j) => `<tr><td style="white-space:normal">${esc(nomC(j))}${j.sexe === "F" ? ' <span class="petit">F</span>' : ""}${j.nouveau ? ' <span class="puce" style="background:var(--gagne-fond);color:var(--gagne)" title="inscrit ou réinscrit depuis la liste précédente de son club">nouveau</span>' : ""}${j.loisir ? ' <span class="puce" title="licence loisir : le club devra la changer pour le faire jouer en championnat">loisir</span>' : ""}</td>
      <td title="${esc(j.categorie_long ?? "")}">${esc(j.categorie ?? "")}</td><td class="n">${cltC(j)}${j.points != null ? ` <span class="petit">/ ${j.points}</span>` : ""}</td>
      ${avecForme ? `<td>${formeC(j)}</td>` : ""}<td class="n">${j.points_mensuels ?? "—"}${j.points_mensuels && j.points ? ecartC(j.points_mensuels - j.points) : ""}</td><td>${meilleurC(j)}</td>
      ${avecForme ? `<td>${horsC(j)}</td>` : ""}${avecFrance ? `<td>${celFr(fr[j.id])}</td>` : ""}</tr>`;
    const entete = `<thead><tr><th>Joueur</th><th>Cat.</th><th class="n">Officiel</th>${avecForme ? '<th title="Victoires sur parties jouées et points gagnés ou perdus depuis le début de la phase, toutes compétitions ; en petit : points virtuels">Phase</th>' : ""}<th class="n">Mensuel</th>
      <th>Meilleur (année)</th>${avecForme ? "<th>Hors championnat</th>" : ""}${avecFrance ? '<th title="Équipe du club dans laquelle le joueur a joué cette phase en championnat de France">Éq. France</th>' : ""}</tr></thead>`;
    const cle = `effp-${club.numero}-${e?.numero ?? ""}`, cles = Object.keys(TRIS_P).filter((x) => avecForme || !["forme", "parties"].includes(x));
    EFFECTIFS_C[cle] = (x) => actifs.slice().sort((a, b) => TRIS_P[x](a) - TRIS_P[x](b) || ptsC(b) - ptsC(a)).map(ligne).join("");
    const tri = cles.includes(triC) ? triC : "points";
    const tris = `<nav class="segments" style="margin:6px 0">${cles.map((x) => `<button type="button" data-tri-effectif="${cle}|${x}" class="${x === tri ? "actif" : ""}">${NOMS_P[x]}</button>`).join("")}</nav>`;
    const partiel = club.effectif_complet === false
      ? `<p class="petit" style="margin:0 2px 6px;color:var(--perdu)">${e?.categories ? "Liste des licenciés du club pas encore lue (pingpocket.fr) : on ne connaît pas encore l'âge de ses joueurs."
        : "Effectif limité aux joueurs alignés cette phase en championnat de France : la liste des licenciés du club (pingpocket.fr, effectif complet, catégories, meilleur classement) n'a pas encore été lue."}</p>` : "";
    const legende = (avecForme ? `Phase : victoires sur parties jouées (7/9 = 7 gagnées sur 9) et points gagnés ou perdus depuis le début de la phase dans toutes les compétitions (championnat, critérium fédéral, tournois…), comme le classement virtuel de Vaires ; en petit, les points virtuels. Hors championnat : les compétitions individuelles jouées. Lu pour ${e?.categories ? "tous les jeunes (sauf les licences loisir)" : "les joueurs déjà alignés et les licenciés à plus de 500 points"}. ` : "")
      + (avecFrance ? "Éq. France : équipe du club dans laquelle le joueur a joué cette phase en championnat de France (×4 = 4 rencontres). " : "")
      + (e?.categories ? `${esc(e.division || "")} : ${esc(e.categories.slice().reverse().map((c) => (noms || {})[c] || c).join(", "))} (la catégorie de l'équipe et les plus jeunes). Les licences loisir sont gardées : le club les changera pour faire jouer ces jeunes ; pas de forme pour elles.` : "");
    return `<p class="petit" style="margin:0 2px 4px">${e?.categories ? `Jeunes qui peuvent jouer en ${esc(e.age || "")} : ` : ""}${actifs.length} joueur${actifs.length > 1 ? "s" : ""}. ${noteListeC(club)}</p>${partiel}
      ${actifs.length ? `${tris}<div class="carte defile" style="padding:6px 4px"><table class="tableau">${entete}<tbody id="${cle}">${EFFECTIFS_C[cle](tri)}</tbody></table></div>` : ""}
      ${legende ? `<p class="petit" style="margin:6px 2px 0">${legende}</p>` : ""}
      ${anciens.length ? `<details style="margin-top:8px"><summary class="petit">Pas encore renouvelés (${anciens.length})</summary>
        <div class="carte defile" style="padding:6px 4px;margin-top:6px"><table class="tableau">${entete}<tbody>${anciens.map(ligne).join("")}</tbody></table></div></details>` : ""}`;
  }
  // Paris, jeunes : les équipes du club adverse en championnat de France cette phase
  function equipesFranceDuClub(club) {
    const fr = (club.equipes || []).slice().sort((a, b) => (a.championnat || "").localeCompare(b.championnat || "") || (a.numero ?? 0) - (b.numero ?? 0));
    return (club.erreur ? `<p class="petit" style="color:var(--perdu);margin:0 2px 6px">⚠ ${esc(club.nom)} : ${esc(club.erreur)}. Relancer la mise à jour plus tard.</p>` : "")
      + (fr.length ? `<p class="petit" style="margin:0 2px 6px">Équipes de ${esc(club.nom)} en championnat de France cette phase : ${fr.map((x) => `<span class="puce">${x.numero ?? "?"}${x.championnat === "F" ? " F" : ""} · ${esc(x.division || "?")}</span>`).join(" ")}</p>`
        : `<p class="petit" style="margin:0 2px 6px">${esc(club.nom)} n'a pas d'équipe en championnat de France cette phase (API FFTT).</p>`);
  }
  function equipesDuClub(club, ch) {
    const idx = Object.fromEntries((club.joueurs || []).map((j) => [j.id, j]));
    const equipes = (club.equipes || []).filter((e) => ch == null || e.championnat === ch)
      .sort((a, b) => (a.championnat || "").localeCompare(b.championnat || "") || (a.numero ?? 0) - (b.numero ?? 0));
    if (!equipes.length) return "";
    const maxJ = Math.max(1, ...equipes.flatMap((e) => (e.compositions || []).map((c) => c.journee || 1)));
    const js = Array.from({ length: maxJ }, (_, i) => i + 1);
    const cell = (e, jn) => ((e.compositions || []).find((x) => x.journee === jn)?.joueurs || [])
      .map((id) => idx[id] ? `${esc(idx[id].nom)} ${esc((idx[id].prenom || "").charAt(0))}. <span class="petit">${cltC(idx[id])}</span>` : esc(id)).join("<br>");
    return `<details style="margin-top:10px"><summary class="petit"><b>${ch == null ? "Championnat de France : qui" : "Qui"} a joué dans quelle équipe</b> (${equipes.length} équipe${equipes.length > 1 ? "s" : ""} du club)</summary>
      <div class="carte defile" style="padding:6px 4px;margin-top:6px"><table class="tableau"><thead><tr><th>Équipe</th>${js.map((jn) => `<th>J${jn}</th>`).join("")}</tr></thead><tbody>
      ${equipes.map((e) => `<tr><td style="white-space:normal"><b>${esc(joli(e.libelle))}</b><br><span class="petit">${esc(e.division || "")}${ch == null && e.championnat === "F" ? " · féminin" : ""}</span></td>${js.map((jn) => `<td style="white-space:normal">${cell(e, jn)}</td>`).join("")}</tr>`).join("")}
      </tbody></table></div></details>`;
  }

  /* Page restée ouverte (application en arrière-plan) : ses données sont celles de son chargement (05/12/2026 : feuille
     de match vue sans son image). maj.json donne la date de la mise à jour en ligne : plus récente, la page se recharge
     au retour sur l'application ou en changeant de vue, sinon un bandeau propose de la recharger. */
  let derniereVerif = 0;
  async function verifierMaj(recharger) {
    if (!MAJ || MAJ.startsWith("__") || Date.now() - derniereVerif < 30000) return;
    derniereVerif = Date.now();
    try {
      const r = await fetch(`${RACINE}maj.json?t=${Date.now()}`, { cache: "no-store" });
      if (!r.ok) return;
      const { maj } = await r.json();
      if (!maj || !(new Date(maj) > new Date(MAJ))) return;
      // Une seule fois par mise à jour (page encore ancienne au rechargement : le bandeau, pas une boucle)
      let deja = null;
      try { deja = sessionStorage.getItem("cvtt-v2-recharge"); } catch (e) { /* rien */ }
      if (recharger && (lire(CLE) || lire(CLE, sessionStorage)) && deja !== maj) {
        try { sessionStorage.setItem("cvtt-v2-recharge", maj); } catch (e) { /* rien */ }
        location.reload(); return;
      }
      if (document.getElementById("maj-en-ligne")) return;
      document.body.insertAdjacentHTML("afterbegin", `<div id="maj-en-ligne" role="status" style="position:sticky;top:0;z-index:60;display:flex;gap:10px;align-items:center;justify-content:center;flex-wrap:wrap;padding:10px 14px;background:var(--nul-fond);color:var(--nul);font-weight:600">
        Mise à jour plus récente en ligne. <button type="button" class="bouton second" onclick="location.reload()">Recharger</button></div>`);
    } catch (e) { /* hors connexion : la page garde ce qu'elle a */ }
  }
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") verifierMaj(true); });
  window.addEventListener("pageshow", (ev) => { if (ev.persisted) verifierMaj(true); });
  window.addEventListener("hashchange", () => verifierMaj(true));
  setInterval(() => { if (document.visibilityState === "visible") verifierMaj(false); }, 10 * 60 * 1000);

  return { RACINE, PAGE, MAJ, VERSION, AUJ, $, esc, lire, ecrire, R, svg, COMPET, joli, sansAccent, iso, enDate, ecart, dateCourte, dateLongue, relatif, heure,
           analyse, prochaineDe, journeePoule, verification, effectif, effectifChampionnat, equipesFranceDuClub, placements, equipesDuClub,
           donnees, facultatif, fichierClub, equipes, rencontres, aVenir, lienRencontre, salle, carteMatch, courbe, signe, nombre, squelettes,
           joueurs, moi, estNouveau, depuis, titre, fenetre, demarrer, ics, sousNav, codeEquipe, imagesEquipe, ongletsEquipe,
           admin: () => !!lire(R.admin) };
})();
