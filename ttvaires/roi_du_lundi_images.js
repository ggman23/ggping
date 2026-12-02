/* Marathonien du lundi : onglets « Images » et « Statistiques » (01/12/2026). Trois images pour le téléphone, dessinées dans la page
   avec les calculs de l'application elle-même (stats, officialStats, rank, sportStats…) : mêmes valeurs
   que les onglets. Ajouté à la page par l’outil du club (avec_images) ; aucune donnée ici.
   Les images restent dans la page de /mardi/ (mot de passe de /lundi/) : rien n'est publié ailleurs. */
(() => {
  "use strict";
  const NOM = "Le Marathonien du lundi";  // 01/12/2026 : gagne le plus assidu, qui joue le plus de matchs
  const L = 1080, M = 24, POLICE = "system-ui,-apple-system,'Segoe UI',Roboto,sans-serif";
  // Version légère (/lundi/ sans mot de passe, 01/12/2026) : rien sur le classement officiel estimé, personne mis en avant
  const LEGER = !!window.ROI_LEGER;
  const cls = (id) => (!LEGER && id === "GG" ? "gg" : "");  // ligne surlignée (GG) : /mardi/ seulement
  const C = {
    fond: "#ffffff", bandeau: "#16324f", sousTitre: "#dbe7f3", entete: "#194b73", texte: "#1e293b",
    doux: "#52657a", zebre: "#f4f7fa", gg: "#e2f1ff", bord: "#dce5ee", diagonale: "#465165", vide: "#607184",
    or: "#f2c94c", argent: "#cfd8e1", bronze: "#e3a873",
  };
  const pol = (taille, gras) => (gras ? "700 " : "400 ") + taille + "px " + POLICE;
  const nombre = (n, dec, mini) => n === null || n === undefined ? "—"
    : Number(n).toLocaleString("fr-FR", { minimumFractionDigits: mini || 0, maximumFractionDigits: dec === undefined ? 1 : dec });

  function toile(hauteur) {
    const c = document.createElement("canvas");
    c.width = L; c.height = Math.ceil(hauteur);
    const g = c.getContext("2d");
    g.fillStyle = C.fond; g.fillRect(0, 0, c.width, c.height);
    g.textBaseline = "middle";
    return [c, g];
  }

  // Texte dans une largeur : police réduite au besoin (jusqu'à `mini`), puis coupé avec « … »
  function ecrire(g, texte, x, y, largeur, taille, gras, couleur, align, mini) {
    texte = String(texte);
    let t = taille;
    g.font = pol(t, gras);
    while (g.measureText(texte).width > largeur && t > (mini || taille * 0.7)) { t -= 1; g.font = pol(t, gras); }
    if (g.measureText(texte).width > largeur) {
      while (texte.length > 1 && g.measureText(texte + "…").width > largeur) texte = texte.slice(0, -1);
      texte += "…";
    }
    g.fillStyle = couleur || C.texte;
    g.textAlign = align || "left";
    g.fillText(texte, align === "center" ? x + largeur / 2 : align === "right" ? x + largeur : x, y);
  }

  function bandeau(g, titre, sousTitre) {
    g.fillStyle = C.bandeau; g.fillRect(0, 0, L, 150);
    ecrire(g, "🏃 " + NOM, M, 52, L - 2 * M, 46, true, "#ffffff");
    ecrire(g, titre + " · " + sousTitre, M, 112, L - 2 * M, 27, false, C.sousTitre);
    return 150;
  }

  function pied(g, y, lignes) {
    for (const l of lignes) { ecrire(g, l, M, y + 16, L - 2 * M, 22, false, C.doux); y += 34; }
    return y;
  }

  function pastille(g, rang, x, y, h) {
    const fond = rang === 1 ? C.or : rang === 2 ? C.argent : rang === 3 ? C.bronze : null;
    if (fond) {
      g.fillStyle = fond; g.beginPath(); g.arc(x, y, h * 0.36, 0, 2 * Math.PI); g.fill();
    }
    ecrire(g, rang, x - 40, y + 1, 80, 28, true, C.texte, "center");
  }

  /* Tableau : colonnes [{titre, largeur (0 = le reste), align, valeur(p), gras, couleur(p)?}] ; lignes triées. */
  function tableau(titre, sousTitre, colonnes, lignes, notes) {
    const H = 58, HE = 64;
    const fixe = colonnes.reduce((n, c) => n + (c.largeur || 0), 0);
    for (const c of colonnes) if (!c.largeur) c.largeur = L - 2 * M - fixe;
    const [c, g] = toile(150 + 20 + HE + lignes.length * H + 24 + notes.length * 34 + 20);
    let y = bandeau(g, titre, sousTitre) + 20;
    g.fillStyle = C.entete; g.fillRect(M, y, L - 2 * M, HE);
    let x = M;
    for (const col of colonnes) {
      ecrire(g, col.titre, x + 10, y + HE / 2 + 1, col.largeur - 20, 25, true, "#ffffff", col.align === "left" ? "left" : "center");
      x += col.largeur;
    }
    y += HE;
    lignes.forEach((p, i) => {
      g.fillStyle = cls(p.id) ? C.gg : i % 2 ? C.zebre : C.fond;
      g.fillRect(M, y, L - 2 * M, H);
      g.fillStyle = C.bord; g.fillRect(M, y + H - 1, L - 2 * M, 1);
      let x = M;
      for (const col of colonnes) {
        if (col.rang) pastille(g, p.rank, x + col.largeur / 2, y + H / 2, H);
        else ecrire(g, col.valeur(p), x + 12, y + H / 2 + 1, col.largeur - 24, 28, !!col.gras,
                    (col.couleur && col.couleur(p)) || C.texte, col.align === "left" ? "left" : "center", 18);
        x += col.largeur;
      }
      y += H;
    });
    pied(g, y + 24, notes);
    return c;
  }

  const trier = (lignes) => lignes.slice().sort((a, b) => (b.points - a.points) || a.name.localeCompare(b.name, "fr"));
  const derniere = () => DATA.sheets.at(-1).date;

  function imageClassement() {
    const tous = stats(), lignes = trier(tous.map((p) => ({ ...p, rank: rank(p, tous) })));
    return tableau("Classement", "du " + date(DATA.sheets[0].date) + " au " + date(derniere()) + " (" + DATA.sheets.length + " soirées)", [
      { titre: "Rang", largeur: 80, rang: true },
      { titre: "Joueur", largeur: 0, align: "left", gras: true, valeur: (p) => p.name },
      { titre: "Points", largeur: 104, gras: true, valeur: (p) => nombre(p.points) },
      // Moy : soirée bonus ramenée au barème normal (onglet Classement, corrections de l’application)
      { titre: "Moy", largeur: 90, valeur: (p) => nombre(p.normalAverage, 1, 1) },
      { titre: "Matchs", largeur: 104, valeur: (p) => p.matches },
      { titre: "Moy M", largeur: 100, valeur: (p) => nombre(p.matchAverage, 1, 1) },
      { titre: "V", largeur: 62, valeur: (p) => p.wins },
      { titre: "D", largeur: 62, valeur: (p) => p.losses },
      { titre: "%V", largeur: 84, valeur: (p) => p.rate === null ? "—" : nombre(Math.round(p.rate), 0) },
    ], lignes, ["Moy : points par présence, chaque soirée bonus ramenée au barème normal.",
                "Moy M : matchs par présence. %V : pourcentage de victoires. Rangs ex æquo à égalité de points.",
                "Barème : victoire 2 points, défaite 1, présence 2 ; soirées bonus : victoire 4, défaite 2, présence 2."]);
  }

  function imageOfficiel() {
    // Les joueurs du PDF encore à 0 point (septembre-octobre sans venir depuis) : comptés, pas listés
    const tous = officialStats(), lignes = trier(tous.map((p) => ({ ...p, rank: rank(p, tous) })).filter((p) => p.points > 0));
    const ajout = DATA.officialIncrementDates.map(date).join(", "), zero = tous.length - lignes.length;
    const hors = lignes.some((p) => p.outsidePDF);
    return tableau("Classement officiel estimé", "au " + date(derniere()), [
      { titre: "Rang", largeur: 110, rang: true },
      { titre: "Joueur", largeur: 0, align: "left", gras: true, valeur: (p) => p.name + (p.outsidePDF ? " *" : "") },
      { titre: "Total", largeur: 150, gras: true, valeur: (p) => nombre(p.points) },
      { titre: "Lundis", largeur: 140, valeur: (p) => p.presence },
      { titre: "Moy", largeur: 130, valeur: (p) => p.presence ? nombre(p.points / p.presence, 1, 1) : "—" },
    ], lignes, ["Estimation non publiée par le club : PDF officiel du " + date(DATA.officialDate) + (ajout ? " + " + ajout : "") + ".",
                "Lundis : présences cumulées. Moy : total divisé par les lundis.",
                "Rangs ex æquo à égalité de points.",
                ...(hors ? ["* Absent du PDF : base confirmée gardée."] : []),
                ...(zero ? [zero + (zero > 1 ? " autres joueurs du PDF à 0 point, non listés." : " autre joueur du PDF à 0 point, non listé.")] : [])]);
  }

  function imageComparaison() {
    const off = LEGER ? stats() : officialStats(), joueurs = sportStats().filter((p) => p.matches > 0);
    const top = trier(off).map((o) => joueurs.find((p) => p.id === o.id)).filter(Boolean).slice(0, 5);
    const compte = {};
    for (const m of sportMatches()) compte[m.winner + "|" + m.loser] = (compte[m.winner + "|" + m.loser] || 0) + 1;
    const adv = joueurs.sort((a, b) => a.name.localeCompare(b.name, "fr"))
      .filter((o) => top.some((p) => (compte[p.id + "|" + o.id] || 0) + (compte[o.id + "|" + p.id] || 0) > 0));
    const H = 54, HE = 118, PREM = 300, col = (L - 2 * M - PREM) / Math.max(top.length, 1);
    const notes = ["Chaque case : victoires–défaites du joueur en haut de la colonne contre l'adversaire de la ligne.",
                   "Joueurs : les 5 premiers du classement" + (LEGER ? "" : " officiel estimé") + ". — : jamais rencontré. Case foncée : lui-même."];
    const [c, g] = toile(150 + 20 + 46 + 16 + HE + adv.length * H + 24 + notes.length * 34 + 20);
    let y = bandeau(g, "Comparaison du top 5", "du " + date(DATA.sheets[0].date) + " au " + date(derniere())) + 20;
    // Légende des couleurs (taux de victoire), comme l'onglet
    const leg = [["0 %", 0, 4], ["40 %", 2, 3], ["50 %", 2, 2], ["60 %", 3, 2], ["100 %", 4, 0]], lc = (L - 2 * M) / leg.length;
    leg.forEach(([t, v, d], i) => {
      g.fillStyle = confrontationColor(v, d); g.fillRect(M + i * lc + 3, y, lc - 6, 46);
      ecrire(g, t, M + i * lc, y + 24, lc, 24, true, "#19344e", "center");
    });
    y += 46 + 16;
    g.fillStyle = C.entete; g.fillRect(M, y, L - 2 * M, HE);
    ecrire(g, "Adversaire", M + 12, y + HE / 2, PREM - 24, 25, true, "#ffffff");
    top.forEach((p, i) => {
      const x = M + PREM + i * col;
      if (cls(p.id)) { g.fillStyle = "#2a6aa0"; g.fillRect(x, y, col, HE); }
      ecrire(g, matrixNicknames[p.id] || p.name.split(" ")[0], x + 6, y + 30, col - 12, 27, true, "#ffffff", "center", 18);
      ecrire(g, p.matches + " matchs", x + 6, y + 68, col - 12, 21, false, C.sousTitre, "center", 15);
      ecrire(g, nombre(p.rate) + " % V", x + 6, y + 96, col - 12, 21, false, C.sousTitre, "center", 15);
    });
    y += HE;
    adv.forEach((o, i) => {
      g.fillStyle = cls(o.id) ? C.gg : i % 2 ? C.zebre : C.fond; g.fillRect(M, y, PREM, H);
      ecrire(g, o.name, M + 12, y + H / 2 + 1, PREM - 20, 23, true, C.texte, "left", 15);
      top.forEach((p, j) => {
        const x = M + PREM + j * col, v = compte[p.id + "|" + o.id] || 0, d = compte[o.id + "|" + p.id] || 0;
        if (p.id === o.id) { g.fillStyle = C.diagonale; g.fillRect(x, y, col, H); }
        else if (v + d) {
          g.fillStyle = confrontationColor(v, d); g.fillRect(x, y, col, H);
          ecrire(g, v + "–" + d, x, y + H / 2 + 1, col, 27, true, "#17324b", "center");
        } else {
          g.fillStyle = i % 2 ? C.zebre : C.fond; g.fillRect(x, y, col, H);
          ecrire(g, "—", x, y + H / 2 + 1, col, 24, false, C.vide, "center");
        }
      });
      g.fillStyle = C.bord; g.fillRect(M, y + H - 1, L - 2 * M, 1);
      y += H;
    });
    for (let j = 0; j <= top.length; j++) { g.fillStyle = C.bord; g.fillRect(M + PREM + j * col - (j === top.length ? 1 : 0), y - adv.length * H, 1, adv.length * H); }
    pied(g, y + 24, notes);
    return c;
  }

  const IMAGES = [
    ["classement", "Classement", imageClassement],
    ["officiel-estime", "Classement officiel estimé", imageOfficiel],
    ["comparaison-top5", "Comparaison du top 5", imageComparaison],
    ["classement-interactif", "Classement interactif", imageInteractif],
    ["statistiques", "Statistiques", imageStatistiques],
  ].filter(([nom]) => !(LEGER && nom === "officiel-estime"));

  function afficher() {
    const zone = document.getElementById("roiImagesListe");
    if (!zone) return;
    const jour = derniere();
    zone.innerHTML = "";
    for (const [nom, titre, faire] of IMAGES) {
      const fig = document.createElement("figure");
      fig.className = "roi-image";
      try {
        const url = faire().toDataURL("image/png"), fichier = "Marathonien_du_lundi_" + nom + "_" + jour + ".png";
        fig.innerHTML = '<figcaption><b>' + esc(titre) + '</b><a class="roi-telecharger" download="' + esc(fichier)
          + '" href="' + url + '">Télécharger</a></figcaption><img alt="' + esc(titre) + '" src="' + url + '">';
      } catch (e) {
        fig.innerHTML = "<figcaption><b>" + esc(titre) + "</b></figcaption><p>Image impossible : " + esc(e.message) + "</p>";
      }
      zone.append(fig);
    }
  }

  /* Application Android (01/12/2026) : une page à mot de passe s'affiche par document.write, qui efface le
     relais des téléchargements ajouté par l'application (android/assets/appli.js) quand il a été posé avant :
     « Téléchargement impossible depuis cette page ». Le même relais est donc refait ici, une fois la page
     affichée : tout lien <a download> vers un fichier de la page (images, exports HTML et JSON) est enregistré
     par l'application dans Téléchargements/CVTT Vaires. Posé sur window (avant celui de l'application, sur
     document) : un seul enregistrement même quand les deux sont là. */
  if (window.Appli && typeof window.Appli.enregistrer === "function" && !window.__roiRelais) {
    window.__roiRelais = true;
    window.addEventListener("click", (ev) => {
      const lien = ev.target && ev.target.closest ? ev.target.closest("a[download]") : null;
      if (!lien || !/^(blob|data):/.test(lien.href)) return;
      ev.preventDefault();
      ev.stopImmediatePropagation();
      const nom = lien.getAttribute("download") || "fichier";
      fetch(lien.href).then((r) => r.blob()).then((blob) => new Promise((ok, ko) => {
        const lecteur = new FileReader();
        lecteur.onload = () => ok([blob.type, String(lecteur.result).split(",")[1] || ""]);
        lecteur.onerror = () => ko(lecteur.error);
        lecteur.readAsDataURL(blob);
      })).then(([type, base64]) => window.Appli.enregistrer(nom, type || "application/octet-stream", base64))
        .catch((e) => { try { window.Appli.erreur(String((e && e.message) || e)); } catch (x) { /* rien */ } });
    }, true);
  }

  /* ---------- Onglet « Statistiques » (01/12/2026) ----------
     Lundis (participants, matchs, intensité), course au titre, évolution du rang, exploits d'après les points
     virtuels du club (DATA.virtualPoints), bilan contre le top 5, assiduité, séries. Courbes : une mesure par
     courbe, axe à partir de 0, couleurs dans un ordre fixe (palette vérifiée pour les daltoniens), légende dès
     deux courbes, valeur au doigt (bulle) et tableaux pour tout relire. */
  const PALETTE = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"];
  const SERIE = PALETTE[0], GRILLE = "#e3e8ee", TEXTE = "#1e293b", GRIS = "#52657a", NS = "http://www.w3.org/2000/svg";
  const SEUIL_EXPLOIT = 100;  // points virtuels d'écart : au-delà, une victoire est un exploit
  const court = (iso) => date(iso).slice(0, 5);
  const nomDe = (id) => DATA.names[id] || id;
  const parDate = (a, b) => a.date.localeCompare(b.date);

  function presentsDe(f) {
    const exclus = new Set(f.zeroPresence || []);
    return f.ids.filter((i) => i && i !== "CANCEL" && !exclus.has(i));
  }

  function soirees() {
    return DATA.sheets.slice().sort(parDate).map((s) => {
      const participants = presentsDe(s).length, matchs = DATA.matches.filter((m) => m.date === s.date).length;
      return { date: s.date, bonus: s.win > 2, participants, matchs, intensite: participants ? 2 * matchs / participants : 0 };
    });
  }

  const top5 = () => trier(LEGER ? stats() : officialStats()).slice(0, 5).map((p) => p.id);  // léger : top 5 du classement

  function rangsDe(points) {
    const v = Object.values(points);
    return Object.fromEntries(Object.entries(points).map(([id, p]) => [id, 1 + v.filter((x) => x > p).length]));
  }

  // Classement officiel à chaque date : PDF publiés (officialHistory, puis le dernier), ensuite estimation
  function officielDansLeTemps() {
    const etapes = [], hist = DATA.officialHistory || {};
    for (const d of Object.keys(hist).sort()) {
      if (d < DATA.officialDate) etapes.push({ date: d, estime: false, points: Object.fromEntries(hist[d].map((p) => [p.id, p.base])) });
    }
    let cumul = Object.fromEntries(DATA.official.map((p) => [p.id, p.base]));
    etapes.push({ date: DATA.officialDate, estime: false, points: cumul });
    for (const d of DATA.officialIncrementDates.slice().sort()) {
      cumul = { ...cumul };
      for (const r of stats(d)) cumul[r.id] = (cumul[r.id] || 0) + r.points;
      etapes.push({ date: d, estime: true, points: cumul });
    }
    for (const e of etapes) e.rangs = rangsDe(e.points);
    return etapes;
  }

  // Points virtuels d'un joueur un lundi : dernier relevé fait ce jour-là ou avant (sinon le plus ancien)
  function pointsVirtuels() {
    const releves = (DATA.virtualPoints || []).slice().sort(parDate);
    return (id, jour) => {
      if (!releves.length) return null;
      let r = releves[0];
      for (const x of releves) if (x.date <= jour) r = x;
      return typeof r.points[id] === "number" ? r.points[id] : null;
    };
  }

  function duels() {
    const pv = pointsVirtuels(), res = [];
    for (const m of sportMatches()) {
      const g = pv(m.winner, m.date), p = pv(m.loser, m.date);
      if (g !== null && p !== null) res.push({ date: m.date, gagnant: m.winner, perdant: m.loser, pg: g, pp: p, ecart: p - g });
    }
    return res;
  }

  function graduations(max, min) {  // à partir de 0 (ou de min), pas ronds (1, 2, 5 × 10^n), environ 4 lignes
    const de = min || 0, brut = Math.max(max - de, 1) / 4, p = Math.pow(10, Math.floor(Math.log10(brut)));
    const pas = [1, 2, 5, 10].map((k) => k * p).find((k) => k >= brut);
    const bas = Math.floor(de / pas) * pas, haut = Math.ceil(Math.max(max, de + 1) / pas) * pas, t = [];
    for (let v = bas; v <= haut + 1e-9; v += pas) t.push(Math.round(v * 1000) / 1000);
    return [t, haut, bas];
  }

  function noeud(nom, attributs, parent) {
    const e = document.createElementNS(NS, nom);
    for (const k in attributs) e.setAttribute(k, attributs[k]);
    if (parent) parent.append(e);
    return e;
  }

  function texte(parent, x, y, contenu, attributs) {
    const t = noeud("text", Object.assign({ x, y, fill: GRIS, "font-size": 12 }, attributs || {}), parent);
    t.textContent = contenu;
    return t;
  }

  function cle(couleur, libelle) {  // trait de couleur + nom (le texte reste dans l'encre du texte)
    const s = document.createElement("span"), i = document.createElement("i");
    s.className = "roi-cle";
    i.style.background = couleur;
    s.append(i, document.createTextNode(libelle));
    return s;
  }

  /* Courbe(s) : o = { dates, bonus?, estime?, series: [{ nom, couleur, valeurs }], unite, decimales?, libre?, min? }
     (min : axe à partir de cette valeur, arrondie, pour des points virtuels ; sinon à partir de 0) */
  function graphique(boite, o) {
    boite.textContent = "";
    const n = o.dates.length, plusieurs = o.series.length > 1, dec = o.decimales || 0;
    if (!n) return;
    if (plusieurs) {
      const leg = document.createElement("div");
      leg.className = "roi-legende";
      o.series.forEach((s) => leg.append(cle(s.couleur, s.nom)));
      boite.append(leg);
    }
    const val = (v) => nombre(v, dec, o.libre ? 0 : dec);  // libre : 962 plutôt que 962,00
    // marge de droite : place de la valeur écrite au dernier lundi (1 019,5 : plus large que 42)
    const L = Math.max(300, boite.clientWidth || 600), H = 250, g = 40, h = 22, b = 46;
    const d = Math.max(42, 14 + 7.5 * Math.max(...o.series.map((s) => val(s.valeurs[n - 1]).length)));
    const [ticks, haut, bas] = graduations(Math.max(...o.series.flatMap((s) => s.valeurs)), o.min);
    const large = L - g - d, x = (i) => g + (n > 1 ? i * large / (n - 1) : large / 2);
    const y = (v) => h + (H - h - b) * (1 - (v - bas) / (haut - bas));
    const svg = noeud("svg", { width: L, height: H, viewBox: `0 0 ${L} ${H}`, role: "img", tabindex: 0,
      "aria-label": o.series.map((s) => s.nom + " : " + o.dates.map((dt, i) => court(dt) + " " + val(s.valeurs[i])).join(", ")).join(" ; ") }, boite);
    svg.style.display = "block";
    for (const v of ticks) {
      noeud("line", { x1: g, x2: L - d, y1: y(v), y2: y(v), stroke: GRILLE, "stroke-width": 1 }, svg);
      texte(svg, g - 8, y(v) + 4, nombre(v), { "text-anchor": "end" });
    }
    const pas = Math.max(1, Math.ceil(n / Math.max(1, Math.floor(large / 40))));  // une date au moins tous les 40 points
    o.dates.forEach((dt, i) => {
      if (i % pas && i !== n - 1) return;
      texte(svg, x(i), H - b + 20, court(dt), { "text-anchor": "middle" });
      const note = o.bonus && o.bonus[i] ? "bonus" : o.estime && o.estime[i] ? "estimé" : "";
      if (note) texte(svg, x(i), H - b + 36, note, { "text-anchor": "middle", "font-size": 11 });
    });
    for (const s of o.series) {
      const trace = s.valeurs.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join("");
      if (!plusieurs) noeud("path", { d: trace + `L${x(n - 1).toFixed(1)},${y(bas)}L${x(0).toFixed(1)},${y(bas)}Z`, fill: s.couleur, "fill-opacity": 0.1 }, svg);
      noeud("path", { d: trace, fill: "none", stroke: s.couleur, "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" }, svg);
    }
    const repere = noeud("line", { y1: h, y2: H - b, stroke: "#9aa8b6", "stroke-width": 1, visibility: "hidden" }, svg);
    for (const s of o.series) {
      s.valeurs.forEach((v, i) => {
        const creux = o.estime && o.estime[i];
        noeud("circle", { cx: x(i), cy: y(v), r: creux ? 3.5 : 4.5, fill: creux ? "#fff" : s.couleur, stroke: creux ? s.couleur : "#fff", "stroke-width": 2 }, svg);
      });
    }
    // Courbe seule et peu de lundis (12 au plus, assez de place) : la valeur de chaque lundi, au-dessus du point
    // s'il est plus haut que ses voisins, sinon en dessous (jamais sur le trait ni sur les dates)
    if (!plusieurs && toutesLesValeurs(n, large)) {
      const vs = o.series[0].valeurs;
      vs.forEach((v, i) => {
        const dessus = audessus(vs, i) || y(v) + 20 > H - b - 4;
        // premier lundi : valeur à droite de l'axe (pas sur les graduations)
        texte(svg, i ? x(i) : x(i) + 3, dessus ? y(v) - 10 : y(v) + 21, val(v),
              { fill: TEXTE, "font-weight": 700, "font-size": 13, "text-anchor": i ? "middle" : "start" });
      });
    }
    // Sinon : au dernier lundi (seulement celles qui ne se chevauchent pas) et au record d'une courbe seule
    let dernierY = -99;
    if (!plusieurs && toutesLesValeurs(n, large)) dernierY = Infinity;
    o.series.map((s) => ({ v: s.valeurs[n - 1] })).sort((a, b2) => b2.v - a.v).forEach(({ v }) => {
      if (dernierY === Infinity || y(v) - dernierY < 15) return;
      texte(svg, x(n - 1) + 8, y(v) + 4, val(v), { fill: TEXTE, "font-weight": 700, "font-size": 13 });
      dernierY = y(v);
    });
    if (!plusieurs && !toutesLesValeurs(n, large)) {
      const vs = o.series[0].valeurs, rec = vs.reduce((k, v, i) => (v > vs[k] ? i : k), 0);
      if (rec !== n - 1) texte(svg, x(rec), y(vs[rec]) - 10, val(vs[rec]), { fill: TEXTE, "font-weight": 700, "font-size": 13, "text-anchor": "middle" });
    }
    const bulle = document.createElement("div");
    bulle.className = "roi-bulle";
    bulle.hidden = true;
    boite.append(bulle);
    let courant = n - 1;
    const montrer = (i) => {
      courant = i;
      repere.setAttribute("x1", x(i)); repere.setAttribute("x2", x(i)); repere.setAttribute("visibility", "visible");
      bulle.textContent = "";
      const quand = "Lundi " + date(o.dates[i]) + (o.bonus && o.bonus[i] ? " · soirée bonus" : "") + (o.estime && o.estime[i] ? " · estimation" : "");
      if (!plusieurs) {
        const fort = document.createElement("b");
        fort.textContent = val(o.series[0].valeurs[i]) + " " + o.unite;
        bulle.append(fort, document.createTextNode(quand));
      } else {
        const tete = document.createElement("div");
        tete.textContent = quand;
        bulle.append(tete);
        o.series.slice().sort((a, b2) => b2.valeurs[i] - a.valeurs[i]).forEach((s) => {
          const ligne = document.createElement("div"), fort = document.createElement("b");
          ligne.className = "roi-ligne";
          fort.textContent = val(s.valeurs[i]);
          const k = document.createElement("i");
          k.style.background = s.couleur;
          ligne.append(k, fort, document.createTextNode(" " + s.nom));
          bulle.append(ligne);
        });
      }
      bulle.hidden = false;
      const lb = bulle.offsetWidth, haut0 = plusieurs ? boite.querySelector(".roi-legende").offsetHeight : 0;
      bulle.style.left = Math.min(Math.max(0, x(i) - lb / 2), L - lb) + "px";
      bulle.style.top = (haut0 + Math.max(0, (plusieurs ? h : y(o.series[0].valeurs[i])) - (plusieurs ? 0 : bulle.offsetHeight + 14))) + "px";
    };
    const cacher = () => { repere.setAttribute("visibility", "hidden"); bulle.hidden = true; };
    const zone = noeud("rect", { x: g, y: 0, width: large + d, height: H - b + 10, fill: "transparent" }, svg);
    const proche = (ev) => {
      const r = svg.getBoundingClientRect(), px = (ev.clientX - r.left) * L / r.width;
      let k = 0;
      o.dates.forEach((_, i) => { if (Math.abs(x(i) - px) < Math.abs(x(k) - px)) k = i; });
      montrer(k);
    };
    zone.addEventListener("pointermove", proche);
    zone.addEventListener("pointerdown", proche);
    zone.addEventListener("pointerleave", (ev) => { if (ev.pointerType === "mouse") cacher(); });
    svg.addEventListener("focus", () => montrer(courant));
    svg.addEventListener("blur", cacher);
    svg.addEventListener("keydown", (ev) => {
      if (ev.key === "ArrowLeft" || ev.key === "ArrowRight") {
        ev.preventDefault();
        montrer(Math.min(n - 1, Math.max(0, courant + (ev.key === "ArrowRight" ? 1 : -1))));
      }
    });
  }

  // Toutes les valeurs écrites sur une courbe seule : jusqu'à 12 lundis, au moins 34 points d'écart entre deux
  const toutesLesValeurs = (n, large) => n <= 12 && (n < 2 || large / (n - 1) >= 34);
  function audessus(vs, i) {  // point au moins aussi haut que la moyenne de ses voisins : valeur au-dessus
    const voisins = [vs[i - 1], vs[i + 1]].filter((v) => v !== undefined);
    return !voisins.length || vs[i] >= voisins.reduce((t, v) => t + v, 0) / voisins.length;
  }

  // Tableau : entêtes, lignes (cellules déjà échappées), classe de chaque ligne (gg)
  function tableauHtml(entetes, lignes) {
    return '<div class="scroll"><table class="roi-tableau"><thead><tr>' + entetes.map((e) => "<th>" + esc(e) + "</th>").join("")
      + "</tr></thead><tbody>" + lignes.map(([cls, cells]) => '<tr class="' + cls + '">' + cells.map((c) => "<td>" + c + "</td>").join("") + "</tr>").join("")
      + "</tbody></table></div>";
  }
  const nomCell = (id, marque) => "<b>" + esc(nomDe(id)) + "</b>" + (marque ? ' <span class="tag">' + esc(marque) + "</span>" : "");
  const evol = (k) => k === null ? "—" : k > 0 ? '<span class="roi-monte">▲ ' + k + "</span>" : k < 0 ? '<span class="roi-baisse">▼ ' + (-k) + "</span>" : '<span class="muted">=</span>';

  function lundis(lignes) {
    const n = lignes.length, moy = (c) => n ? lignes.reduce((t, l) => t + l[c], 0) / n : 0;
    const record = (c) => lignes.reduce((a, l) => (!a || l[c] > a[c] ? l : a), null), rp = record("participants"), rm = record("matchs");
    $("roiStatsChiffres").innerHTML = metric(n, "lundis joués") + metric(nombre(moy("participants")), "participants en moyenne")
      + metric(nombre(moy("matchs")), "matchs en moyenne")
      + (rp ? metric(rp.participants, "participants au plus (" + court(rp.date) + ")") : "")
      + (rm ? metric(rm.matchs, "matchs au plus (" + court(rm.date) + ")") : "");
    const dates = lignes.map((l) => l.date), bonus = lignes.map((l) => l.bonus);
    graphique($("roiStatsParticipants"), { dates, bonus, unite: "participants", series: [{ nom: "Participants", couleur: SERIE, valeurs: lignes.map((l) => l.participants) }] });
    graphique($("roiStatsMatchs"), { dates, bonus, unite: "matchs", series: [{ nom: "Matchs", couleur: SERIE, valeurs: lignes.map((l) => l.matchs) }] });
    graphique($("roiStatsIntensite"), { dates, bonus, unite: "matchs par participant", decimales: 1,
      series: [{ nom: "Matchs par participant", couleur: SERIE, valeurs: lignes.map((l) => l.intensite) }] });
    $("roiStatsTableau").innerHTML = tableauHtml(["Lundi", "Participants", "Matchs", "Matchs / participant"],
      lignes.map((l) => ["", [esc(date(l.date)) + (l.bonus ? ' <span class="tag">bonus</span>' : ""), l.participants, l.matchs, esc(nombre(l.intensite, 1, 1))]])
        .concat([["", ["<b>Moyenne</b>", "<b>" + esc(nombre(moy("participants"))) + "</b>", "<b>" + esc(nombre(moy("matchs"))) + "</b>",
          "<b>" + esc(nombre(moy("intensite"), 1, 1)) + "</b>"]]]));
  }

  function course() {
    if (!$("roiStatsCourse")) return;  // pas dans la version légère
    const etapes = officielDansLeTemps(), top = top5(), ids = top.includes("GG") || !DATA.names.GG ? top : top.concat("GG");
    graphique($("roiStatsCourse"), { dates: etapes.map((e) => e.date), estime: etapes.map((e) => e.estime), unite: "points",
      series: ids.map((id, i) => ({ nom: nomDe(id), couleur: PALETTE[i], valeurs: etapes.map((e) => e.points[id] || 0) })) });
  }

  function evolutionRangs() {
    if (!$("roiStatsRangs")) return;
    const etapes = officielDansLeTemps(), der = etapes.at(-1), avant = etapes.at(-2);
    const debut = etapes.find((e) => (new Date(der.date) - new Date(e.date)) / 864e5 <= 28) || etapes[0];
    const ids = Object.keys(der.points).filter((id) => der.points[id] > 0)
      .sort((a, b) => der.rangs[a] - der.rangs[b] || nomDe(a).localeCompare(nomDe(b), "fr"));
    const rang = (e, id) => (e.points[id] || 0) > 0 ? e.rangs[id] : null;
    const gain = (e, id) => rang(e, id) === null ? null : rang(e, id) - der.rangs[id];
    const meilleur = (e) => {
      const g = ids.map((id) => [id, gain(e, id)]).filter(([, k]) => k !== null && k > 0), max = Math.max(0, ...g.map(([, k]) => k));
      return max ? [max, g.filter(([, k]) => k === max).map(([id]) => nomDe(id))] : null;
    };
    const m4 = debut !== der ? meilleur(debut) : null, m1 = avant ? meilleur(avant) : null;
    const qui = (noms) => noms.slice(0, 3).join(", ") + (noms.length > 3 ? " et " + (noms.length - 3) + " autres" : "");
    const tuile = (m, quand) => metric("+" + m[0], (m[0] > 1 ? "places gagnées " : "place gagnée ") + quand + " : " + qui(m[1]));
    let html = '<div class="metrics">' + (m4 ? tuile(m4, "depuis le " + court(debut.date)) : "")
      + (m1 ? tuile(m1, "au dernier lundi") : "") + "</div>";
    html += tableauHtml(["Joueur"].concat(etapes.map((e) => court(e.date) + (e.estime ? " (est.)" : ""))).concat(["Depuis le " + court(debut.date)]),
      ids.map((id) => [cls(id), [nomCell(id)].concat(etapes.map((e) => rang(e, id) === null ? "—" : String(rang(e, id)))).concat([evol(gain(debut, id))])]));
    $("roiStatsRangs").innerHTML = html;
  }

  function exploitsTries() {
    return duels().filter((e) => e.ecart >= SEUIL_EXPLOIT).sort((a, b) => b.ecart - a.ecart || b.date.localeCompare(a.date));
  }

  function sectionExploits() {
    const zone = $("roiStatsExploits"), tous = duels(), releves = (DATA.virtualPoints || []).slice().sort(parDate);
    if (!releves.length) { zone.innerHTML = '<p class="notice">Points virtuels pas encore relevés : les exploits s’afficheront à la prochaine mise à jour.</p>'; return; }
    const ex = exploitsTries(), pts = (v) => nombre(v, 1, 1);
    const departages = tous.filter((e) => e.ecart !== 0), favoris = departages.filter((e) => e.ecart < 0).length;
    const dernier = derniere(), duJour = ex.filter((e) => e.date === dernier);
    let html = '<p class="muted">Victoire contre un joueur qui a au moins ' + SEUIL_EXPLOIT + " points virtuels de plus. Points virtuels du club relevés le "
      + releves.map((r) => esc(date(r.date))).join(", ") + ".</p>";
    html += '<div class="metrics">' + metric(ex.length, "exploits (sur " + tous.length + " matchs)")
      + (departages.length ? metric(Math.round(100 * favoris / departages.length) + " %", "des matchs gagnés par le mieux classé") : "")
      + (duJour.length ? metric("+" + pts(duJour[0].ecart), "plus gros exploit du " + court(dernier) + " : " + nomDe(duJour[0].gagnant)) : "") + "</div>";
    if (ex.length) {
      html += '<div class="roi-podium">' + ex.slice(0, 3).map((e, i) => '<div class="roi-exploit roi-exploit-' + (i + 1) + '"><span class="roi-medaille">'
        + ["🥇", "🥈", "🥉"][i] + '</span><strong>+' + esc(pts(e.ecart)) + " points</strong><span><b>" + esc(nomDe(e.gagnant)) + "</b> (" + esc(pts(e.pg))
        + ") bat <b>" + esc(nomDe(e.perdant)) + "</b> (" + esc(pts(e.pp)) + ")</span><small>lundi " + esc(date(e.date)) + "</small></div>").join("") + "</div>";
    }
    const parJoueur = {};
    for (const e of tous) {
      if (e.ecart <= 0) continue;
      const j = parJoueur[e.gagnant] || (parJoueur[e.gagnant] = { perfs: 0, exploits: 0, max: 0 });
      j.perfs++;
      if (e.ecart >= SEUIL_EXPLOIT) j.exploits++;
      j.max = Math.max(j.max, e.ecart);
    }
    const pv = pointsVirtuels(), ids = Object.keys(parJoueur).sort((a, b) => parJoueur[b].exploits - parJoueur[a].exploits || parJoueur[b].max - parJoueur[a].max);
    if (ids.length) {
      html += "<h4>Par joueur</h4>" + tableauHtml(["Joueur", "Points virtuels", "Exploits", "Victoires contre mieux classé", "Plus gros écart"],
        ids.map((id) => [cls(id), [nomCell(id), esc(pts(pv(id, dernier))), parJoueur[id].exploits, parJoueur[id].perfs, "+" + esc(pts(parJoueur[id].max))]]));
    }
    if (ex.length) {
      html += "<details><summary>Tous les exploits (" + ex.length + ")</summary>" + tableauHtml(["Lundi", "Vainqueur", "Battu", "Écart"],
        ex.map((e) => [cls(e.gagnant), [esc(court(e.date)), esc(nomDe(e.gagnant)) + " (" + esc(pts(e.pg)) + ")", esc(nomDe(e.perdant)) + " (" + esc(pts(e.pp)) + ")",
          "<b>+" + esc(pts(e.ecart)) + "</b>"]])) + "</details>";
    }
    zone.innerHTML = html;
  }

  function bilanTop5() {
    const top = new Set(top5()), b = {};
    for (const m of sportMatches()) {
      if (top.has(m.loser)) (b[m.winner] || (b[m.winner] = { v: 0, d: 0 })).v++;
      if (top.has(m.winner)) (b[m.loser] || (b[m.loser] = { v: 0, d: 0 })).d++;
    }
    const pct = (r) => r.v / (r.v + r.d);
    const ids = Object.keys(b).sort((a, c) => pct(b[c]) - pct(b[a]) || (b[c].v + b[c].d) - (b[a].v + b[a].d) || nomDe(a).localeCompare(nomDe(c), "fr"));
    $("roiStatsTop5").innerHTML = '<p class="muted">Top 5 ' + (LEGER ? "du classement" : "de l’officiel estimé") + " : " + [...top].map((id) => esc(nomDe(id))).join(", ") + ".</p>"
      + tableauHtml(["Joueur", "V", "D", "% V"], ids.map((id) => [cls(id), [nomCell(id, top.has(id) ? "top 5" : ""), b[id].v, b[id].d,
        "<b>" + Math.round(100 * pct(b[id])) + " %</b>"]]));
  }

  function assiduite() {
    const feuilles = DATA.sheets.slice().sort(parDate), presents = feuilles.map((f) => new Set(presentsDe(f)));
    const off = LEGER ? {} : Object.fromEntries(officialStats().map((p) => [p.id, p]));
    const ids = [...new Set(Object.keys(off).filter((id) => off[id].presence > 0).concat(presents.flatMap((s) => [...s])))];
    const lignes = ids.map((id) => {
      const la = presents.map((s) => s.has(id));
      let max = 0, run = 0;
      for (const p of la) { run = p ? run + 1 : 0; max = Math.max(max, run); }
      return { id, saison: off[id] ? off[id].presence : la.filter(Boolean).length, depuis: la.filter(Boolean).length, la, max, enCours: run };
    }).sort((a, b) => b.saison - a.saison || b.depuis - a.depuis || nomDe(a.id).localeCompare(nomDe(b.id), "fr"));
    $("roiStatsAssiduite").innerHTML = '<p class="muted">Lundis : ' + (LEGER ? "présences depuis le " + esc(court(feuilles[0].date))
      : "présences de la saison (classement officiel estimé)") + ". Depuis le "
      + esc(court(feuilles[0].date)) + " : ● présent, ○ absent, une marque par lundi ; séries de lundis d’affilée.</p>"
      + tableauHtml(["Joueur", "Lundis", "Depuis le " + court(feuilles[0].date), "Plus longue série", "Série en cours"],
        lignes.map((l) => [cls(l.id), [nomCell(l.id), "<b>" + l.saison + "</b>", '<span class="roi-points">' + l.la.map((p) => (p ? "●" : "○")).join("") + "</span>",
          l.max, l.enCours || "—"]]));
  }

  function seriesSoirees() {
    const feuilles = DATA.sheets.slice().sort(parDate), res = {};
    for (const f of feuilles) {
      for (const id of presentsDe(f)) {
        const ms = DATA.matches.filter((m) => m.date === f.date);
        const v = ms.filter((m) => m.winner === id).length, d = ms.filter((m) => m.loser === id).length;
        (res[id] || (res[id] = [])).push({ date: f.date, v, d });
      }
    }
    const lignes = Object.entries(res).filter(([, s]) => s.some((x) => x.v + x.d > 0)).map(([id, s]) => {
      let max = 0, run = 0;
      for (const x of s) { run = x.v > x.d ? run + 1 : 0; max = Math.max(max, run); }
      const best = s.reduce((a, x) => (!a || x.v > a.v || (x.v === a.v && x.d < a.d) || (x.v === a.v && x.d === a.d && x.date > a.date) ? x : a), null);
      return { id, max, enCours: run, sans: s.filter((x) => x.v > 0 && x.d === 0).length, best };
    }).sort((a, b) => b.max - a.max || b.sans - a.sans || b.best.v - a.best.v || nomDe(a.id).localeCompare(nomDe(b.id), "fr"));
    $("roiStatsSeries").innerHTML = tableauHtml(["Joueur", "Soirées gagnantes d’affilée", "En cours", "Soirées sans défaite", "Meilleure soirée"],
      lignes.map((l) => [cls(l.id), [nomCell(l.id), "<b>" + l.max + "</b>", l.enCours || "—", l.sans,
        esc(l.best.v + " V – " + l.best.d + " D (" + court(l.best.date) + ")")]]));
  }

  /* ---------- 9 statistiques de plus (01/12/2026) ---------- */
  const surnom = (id) => (typeof matrixNicknames !== "undefined" && matrixNicknames[id]) || nomDe(id).split(" ")[0];
  const pct = (a, n) => n ? Math.round(100 * a / n) + " %" : "—";
  const signe = (v, dec) => {  // +1,2 / −0,3 / 0,0 (pas de « −0,0 »)
    const r = Math.round(v * Math.pow(10, dec)) / Math.pow(10, dec);
    return (r > 0 ? "+" : r < 0 ? "−" : "") + nombre(Math.abs(r), dec, dec);
  };
  const couleurSigne = (v, txt) => v >= 0.05 ? '<span class="roi-monte">' + txt + "</span>" : v <= -0.05 ? '<span class="roi-baisse">' + txt + "</span>" : txt;

  // Bilans de chaque paire (matchs retenus pour les confrontations)
  function bilans() {
    const b = {};
    for (const m of sportMatches()) {
      const k = (x, y) => (b[x] || (b[x] = {}))[y] || (b[x][y] = { v: 0, d: 0 });
      k(m.winner, m.loser).v++;
      k(m.loser, m.winner).d++;
    }
    return b;
  }

  // Points d'une soirée, bonus ramené au barème normal (comme l'onglet Classement)
  function soireesDe() {
    const res = {};
    for (const f of DATA.sheets.slice().sort(parDate)) {
      const ms = DATA.matches.filter((m) => m.date === f.date), ici = new Set(presentsDe(f));
      const ids = new Set([...ici, ...ms.flatMap((m) => [m.winner, m.loser])]);
      for (const id of ids) {
        const v = ms.filter((m) => m.winner === id).length, d = ms.filter((m) => m.loser === id).length;
        const adj = (DATA.scoreAdjustments || []).filter((a) => a.date === f.date && a.id === id).reduce((t, a) => t + a.points, 0);
        const present = ici.has(id) ? 1 : 0;
        (res[id] || (res[id] = [])).push({ date: f.date, v, d, present, points: v * 2 + d + present * f.presence + (f.win > 0 ? adj * 2 / f.win : adj) });
      }
    }
    return res;
  }

  // 9. Effet bonus : soirées bonus et normales comparées
  function effetBonus() {
    const lignes = soirees(), groupes = [["Soirées normales", lignes.filter((l) => !l.bonus)], ["Soirées bonus", lignes.filter((l) => l.bonus)]];
    const moy = (ls, c, dec) => ls.length ? esc(nombre(ls.reduce((t, l) => t + l[c], 0) / ls.length, dec, dec)) : "—";
    const nb = groupes[1][1].length;
    const [normales, bonusL] = groupes.map(([, ls]) => ls);
    $("roiStatsBonus").innerHTML = "<h4>Effet bonus</h4>" + tableauHtml(["", "Soirées normales", "Soirées bonus"], [
      ["", ["<b>Nombre de soirées</b>", normales.length, bonusL.length]],
      ["", ["<b>Participants en moyenne</b>", moy(normales, "participants", 1), moy(bonusL, "participants", 1)]],
      ["", ["<b>Matchs en moyenne</b>", moy(normales, "matchs", 1), moy(bonusL, "matchs", 1)]],
      ["", ["<b>Matchs par participant</b>", moy(normales, "intensite", 1), moy(bonusL, "intensite", 1)]]])
      + (nb && nb < 3 ? '<p class="muted">' + (nb === 1 ? "Une seule soirée bonus" : nb + " soirées bonus seulement") + " : à prendre avec prudence.</p>" : "");
  }

  // 8. Écart au leader (classement officiel, dernière date)
  function ecartLeader() {
    if (!$("roiStatsEcart")) return;
    const der = officielDansLeTemps().at(-1), ids = Object.keys(der.points).filter((id) => der.points[id] > 0)
      .sort((a, b) => der.points[b] - der.points[a] || nomDe(a).localeCompare(nomDe(b), "fr"));
    if (!ids.length) return;
    const tete = der.points[ids[0]], valeurs = [...new Set(ids.map((id) => der.points[id]))];
    $("roiStatsEcart").innerHTML = "<h4>Écart au leader" + (der.estime ? " (estimation au " + esc(court(der.date)) + ")" : "") + "</h4>"
      + '<p class="muted">Victoires pour rattraper : sur une soirée normale (2 points la victoire), sans que le leader marque.</p>'
      + tableauHtml(["Joueur", "Points", "Écart au 1er", "Victoires pour rattraper", "Écart avec celui devant"], ids.map((id) => {
        const p = der.points[id], devant = valeurs.filter((v) => v > p).pop();
        return [cls(id), [nomCell(id), "<b>" + p + "</b>", p === tete ? "leader" : "−" + (tete - p), p === tete ? "—" : Math.ceil((tete - p) / 2),
          devant === undefined ? "—" : "−" + (devant - p)]];
      }));
  }

  // 1 à 3. Face à face : rivalités, bêtes noires et clients, jamais rencontrés
  function faceAFace() {
    const b = bilans(), paires = [];
    for (const a of Object.keys(b)) for (const c of Object.keys(b[a])) {
      if (a < c) paires.push({ a, c, v: b[a][c].v, d: b[a][c].d, n: b[a][c].v + b[a][c].d });
    }
    paires.forEach((p) => { if (p.d > p.v || (p.d === p.v && nomDe(p.c).localeCompare(nomDe(p.a), "fr") < 0)) [p.a, p.c, p.v, p.d] = [p.c, p.a, p.d, p.v]; });
    paires.sort((x, y) => y.n - x.n || Math.abs(x.v - x.d) - Math.abs(y.v - y.d) || nomDe(x.a).localeCompare(nomDe(y.a), "fr"));
    let html = "<h4>Rivalités : les paires qui se sont le plus affrontées</h4>" + tableauHtml(["Paire", "Matchs", "Bilan"],
      paires.slice(0, 10).map((p) => ["", ["<b>" + esc(nomDe(p.a)) + "</b> – " + esc(nomDe(p.c)), p.n, "<b>" + p.v + "–" + p.d + "</b>"]]));
    const ids = Object.keys(b).sort((x, y) => nomDe(x).localeCompare(nomDe(y), "fr")), lignes = [];
    for (const id of ids) {
      const adv = Object.entries(b[id]);
      const noire = adv.filter(([, r]) => r.v === 0 && r.d >= 2).sort((x, y) => y[1].d - x[1].d || nomDe(x[0]).localeCompare(nomDe(y[0]), "fr"))[0];
      const client = adv.filter(([, r]) => r.d === 0 && r.v >= 2).sort((x, y) => y[1].v - x[1].v || nomDe(x[0]).localeCompare(nomDe(y[0]), "fr"))[0];
      if (noire || client) lignes.push([cls(id), [nomCell(id), noire ? esc(nomDe(noire[0])) + " (0–" + noire[1].d + ")" : "—",
        client ? esc(nomDe(client[0])) + " (" + client[1].v + "–0)" : "—"]]);
    }
    html += "<h4>Bêtes noires et clients</h4>" + '<p class="muted">Bête noire : jamais battu en 2 matchs ou plus. Client : toujours battu en 2 matchs ou plus.</p>'
      + tableauHtml(["Joueur", "Bête noire", "Client"], lignes);
    // Jamais rencontrés : entre habitués (présents au moins 2 lundis)
    const presences = {};
    for (const f of DATA.sheets) for (const id of presentsDe(f)) presences[id] = (presences[id] || 0) + 1;
    const habitues = Object.keys(presences).filter((id) => presences[id] >= 2).sort((x, y) => nomDe(x).localeCompare(nomDe(y), "fr"));
    const joue = (x, y) => DATA.matches.some((m) => (m.winner === x && m.loser === y) || (m.winner === y && m.loser === x));
    html += "<h4>Jamais rencontrés</h4>" + '<p class="muted">Entre habitués (présents au moins 2 lundis) : ' + habitues.length + " joueurs.</p>"
      + tableauHtml(["Joueur", "Habitués affrontés", "Jamais affrontés"], habitues.map((id) => {
        const jamais = habitues.filter((o) => o !== id && !joue(id, o));
        return [cls(id), [nomCell(id), (habitues.length - 1 - jamais.length) + " / " + (habitues.length - 1),
          jamais.length ? esc(jamais.map(surnom).join(", ")) : "<b>tous rencontrés</b>"]];
      }));
    $("roiStatsFaceAFace").innerHTML = html;
  }

  // 4. Surperformance : victoires réelles comparées aux victoires attendues d'après l'écart de points virtuels
  function probabilite() {
    const ecarts = duels().map((e) => e.pg - e.pp);
    if (ecarts.length < 10) return null;
    let meilleur = 400, max = -Infinity;
    for (let s = 50; s <= 1500; s += 10) {  // échelle de la courbe calée sur les matchs du lundi
      const ll = ecarts.reduce((t, e) => t - Math.log(1 + Math.pow(10, -e / s)), 0);
      if (ll > max) { max = ll; meilleur = s; }
    }
    const p = (e) => 1 / (1 + Math.pow(10, -e / meilleur));
    p.echelle = meilleur;
    return p;
  }

  function niveau() {
    const zone = $("roiStatsNiveau"), p = probabilite();
    if (!p) { zone.innerHTML = '<p class="notice">Pas assez de matchs avec des points virtuels pour l’instant.</p>'; return; }
    const r = {};
    for (const e of duels()) {
      const g = r[e.gagnant] || (r[e.gagnant] = { n: 0, v: 0, att: 0 }), q = r[e.perdant] || (r[e.perdant] = { n: 0, v: 0, att: 0 });
      g.n++; g.v++; g.att += p(e.pg - e.pp);
      q.n++; q.att += p(e.pp - e.pg);
    }
    const ids = Object.keys(r).sort((a, b) => (r[b].v - r[b].att) - (r[a].v - r[a].att));
    let html = '<p class="muted">Chance de gagner d’après l’écart de points virtuels, calculée sur tous les matchs du lundi : à 100 points d’écart, le mieux classé gagne '
      + Math.round(100 * p(100)) + " % du temps ; à 250 points, " + Math.round(100 * p(250)) + " %. Écart : victoires réelles moins victoires attendues.</p>"
      + tableauHtml(["Joueur", "Écart", "Victoires / matchs", "Attendues"], ids.map((id) => {
        const x = r[id], ec = x.v - x.att;
        return [cls(id), [nomCell(id), "<b>" + couleurSigne(ec, esc(signe(ec, 1))) + "</b>", x.v + " / " + x.n, esc(nombre(x.att, 1, 1))]];
      }));
    zone.innerHTML = html;
    nuage();
  }

  // 5. Assiduité ou niveau : points virtuels (axe horizontal), points au classement (vertical), couleur = lundis
  const BLEUS = ["#84b9f3", "#519ced", "#257de0", "#1b64be", "#0f4a96"];  // de peu de lundis à beaucoup (rampe bleue)
  function nuage() {
    if (!$("roiStatsNuage")) return;
    const boite = $("roiStatsNuage"), pv = pointsVirtuels(), der = derniere();
    const joueurs = officialStats().filter((o) => o.points > 0).map((o) => ({ id: o.id, y: o.points, lundis: o.presence, x: pv(o.id, der) }))
      .filter((j) => j.x !== null);
    boite.textContent = "";
    if (joueurs.length < 2) return;
    const maxL = Math.max(...joueurs.map((j) => j.lundis)), teinte = (l) => BLEUS[Math.min(BLEUS.length - 1, Math.floor((l - 1) * BLEUS.length / Math.max(1, maxL)))];
    const leg = document.createElement("div");
    leg.className = "roi-legende";
    leg.append(document.createTextNode("Couleur : nombre de lundis, de "));
    BLEUS.forEach((c) => { const i = document.createElement("i"); i.className = "roi-pastille"; i.style.background = c; leg.append(i); });
    leg.append(document.createTextNode(" peu à beaucoup (" + maxL + " au plus)"));
    boite.append(leg);
    const L = Math.max(300, boite.clientWidth || 600), H = Math.round(Math.min(480, Math.max(380, L * 0.75))), g = 44, d = 18, h = 34, b = 44;
    const xs = joueurs.map((j) => j.x), [ty, hautY] = graduations(Math.max(...joueurs.map((j) => j.y)));
    const pasX = [50, 100, 200, 250, 500].find((k) => (Math.max(...xs) - Math.min(...xs)) / k <= 6) || 500;
    const x0 = Math.floor(Math.min(...xs) / pasX) * pasX, x1 = Math.ceil(Math.max(...xs) / pasX) * pasX;
    const X = (v) => g + (L - g - d) * (v - x0) / Math.max(1, x1 - x0), Y = (v) => h + (H - h - b) * (1 - v / hautY);
    const svg = noeud("svg", { width: L, height: H, viewBox: `0 0 ${L} ${H}`, role: "img", tabindex: 0,
      "aria-label": "Points virtuels et points au classement : " + joueurs.map((j) => nomDe(j.id) + " " + nombre(j.x) + " / " + j.y).join(", ") }, boite);
    svg.style.display = "block";
    for (const v of ty) {
      noeud("line", { x1: g, x2: L - d, y1: Y(v), y2: Y(v), stroke: GRILLE, "stroke-width": 1 }, svg);
      texte(svg, g - 8, Y(v) + 4, nombre(v), { "text-anchor": "end" });
    }
    for (let v = x0; v <= x1; v += pasX) {
      noeud("line", { x1: X(v), x2: X(v), y1: h, y2: H - b, stroke: GRILLE, "stroke-width": 1 }, svg);
      texte(svg, X(v), H - b + 18, nombre(v), { "text-anchor": "middle" });
    }
    texte(svg, L - d, H - 6, "points virtuels →", { "text-anchor": "end", "font-size": 11 });
    texte(svg, 4, 14, "↑ points au classement", { "font-size": 11 });
    const places = [];
    joueurs.sort((a, c) => c.y - a.y).forEach((j) => {
      noeud("circle", { cx: X(j.x), cy: Y(j.y), r: 6, fill: teinte(j.lundis), stroke: "#fff", "stroke-width": 2 }, svg);
    });
    joueurs.forEach((j) => {  // surnoms qui ne se chevauchent pas (les autres : dans la bulle et le tableau)
      const t = surnom(j.id), w = t.length * 6.2 + 4, cx = X(j.x), cy = Y(j.y);
      const essais = [[cx + 9, cy + 4, "start"], [cx - 9, cy + 4, "end"], [cx, cy - 10, "middle"], [cx, cy + 18, "middle"]];
      for (const [tx, ty2, ancre] of essais) {
        const gx = ancre === "start" ? tx : ancre === "end" ? tx - w : tx - w / 2, boiteT = [gx, ty2 - 11, gx + w, ty2 + 3];
        if (boiteT[0] < g || boiteT[2] > L - 2 || boiteT[1] < 0 || boiteT[3] > H - b) continue;
        const touche = places.some((q) => !(boiteT[2] < q[0] || boiteT[0] > q[2] || boiteT[3] < q[1] || boiteT[1] > q[3]))
          || joueurs.some((k) => k !== j && X(k.x) > boiteT[0] - 6 && X(k.x) < boiteT[2] + 6 && Y(k.y) > boiteT[1] - 6 && Y(k.y) < boiteT[3] + 6);
        if (touche) continue;
        places.push(boiteT);
        texte(svg, tx, ty2, t, { "text-anchor": ancre, "font-size": 11, fill: TEXTE });
        break;
      }
    });
    const bulle = document.createElement("div");
    bulle.className = "roi-bulle";
    bulle.hidden = true;
    boite.append(bulle);
    const zone = noeud("rect", { x: 0, y: 0, width: L, height: H, fill: "transparent" }, svg);
    const proche = (ev) => {
      const r = svg.getBoundingClientRect(), px = (ev.clientX - r.left) * L / r.width, py = (ev.clientY - r.top) * H / r.height;
      const j = joueurs.reduce((a, k) => (Math.hypot(X(k.x) - px, Y(k.y) - py) < Math.hypot(X(a.x) - px, Y(a.y) - py) ? k : a), joueurs[0]);
      bulle.textContent = "";
      const fort = document.createElement("b");
      fort.textContent = nomDe(j.id);
      bulle.append(fort, document.createTextNode(nombre(j.x, 1, 1) + " points virtuels · " + j.y + " points au classement · " + j.lundis + " lundis"));
      bulle.hidden = false;
      const lb = bulle.offsetWidth, haut0 = leg.offsetHeight + 4;
      bulle.style.left = Math.min(Math.max(0, X(j.x) - lb / 2), L - lb) + "px";
      bulle.style.top = (haut0 + Math.max(0, Y(j.y) - bulle.offsetHeight - 12)) + "px";
    };
    zone.addEventListener("pointermove", proche);
    zone.addEventListener("pointerdown", proche);
    zone.addEventListener("pointerleave", (ev) => { if (ev.pointerType === "mouse") bulle.hidden = true; });
    const tableau = document.createElement("details");
    tableau.innerHTML = "<summary>Voir le tableau</summary>" + tableauHtml(["Joueur", "Points virtuels", "Points au classement", "Lundis"],
      joueurs.slice().sort((a, c) => c.y - a.y).map((j) => [cls(j.id), [nomCell(j.id), esc(nombre(j.x, 1, 1)), j.y, j.lundis]]));
    boite.append(tableau);
  }

  // 6. Forme du moment : 2 derniers lundis comparés à la moyenne depuis le premier lundi suivi
  function forme() {
    const feuilles = DATA.sheets.slice().sort(parDate), recents = new Set(feuilles.slice(-2).map((f) => f.date)), par = soireesDe();
    const lignes = Object.entries(par).map(([id, s]) => {
      const tout = s.filter((x) => x.present), rec = tout.filter((x) => recents.has(x.date));
      if (!rec.length) return null;
      const moy = (ls) => ls.reduce((t, x) => t + x.points, 0) / ls.length;
      return { id, rec, mr: moy(rec), ms: moy(tout), v: rec.reduce((t, x) => t + x.v, 0), d: rec.reduce((t, x) => t + x.d, 0) };
    }).filter(Boolean).sort((a, b) => b.mr - a.mr || nomDe(a.id).localeCompare(nomDe(b.id), "fr"));
    const tendance = (l) => l.mr - l.ms >= 2 ? '<span class="roi-monte">▲ en forme</span>' : l.mr - l.ms <= -2 ? '<span class="roi-baisse">▼ en baisse</span>' : '<span class="muted">= stable</span>';
    $("roiStatsForme").innerHTML = '<p class="muted">Points par présence (bonus ramené au barème normal) sur les 2 derniers lundis ('
      + [...recents].map((d) => esc(court(d))).join(" et ") + "), comparés à la moyenne depuis le " + esc(court(feuilles[0].date)) + " ; ▲ ou ▼ à partir de 2 points d’écart.</p>"
      + tableauHtml(["Joueur", "2 derniers lundis", "Moyenne", "Tendance"], lignes.map((l) => [cls(l.id), [nomCell(l.id),
        "<b>" + esc(nombre(l.mr, 1, 1)) + '</b><br><small class="muted">' + l.v + " V – " + l.d + " D</small>", esc(nombre(l.ms, 1, 1)), tendance(l)]]));
  }

  // 7. Records individuels sur une soirée
  function records() {
    const tout = Object.entries(soireesDe()).flatMap(([id, s]) => s.map((x) => ({ id, ...x, n: x.v + x.d })));
    const cartes = [
      ["Le plus de victoires", (x) => x.v, (x) => x.v + " victoires (" + x.v + " V – " + x.d + " D)", () => true],
      ["Le plus de matchs", (x) => x.n, (x) => x.n + " matchs", () => true],
      ["Le plus de points (bonus ramené)", (x) => x.points, (x) => nombre(x.points, 1) + " points", (x) => x.present],
      ["Le meilleur % de victoires (5 matchs au moins)", (x) => x.v / x.n, (x) => pct(x.v, x.n) + " (" + x.v + " V – " + x.d + " D)", (x) => x.n >= 5],
    ];
    $("roiStatsRecords").innerHTML = '<div class="roi-records">' + cartes.map(([titre, cle, txt, garde]) => {
      const vus = new Set(), top = tout.filter(garde).sort((a, b) => cle(b) - cle(a) || b.n - a.n || a.date.localeCompare(b.date))
        .filter((x) => !vus.has(x.id) && vus.add(x.id)).slice(0, 3);  // la meilleure soirée de chacun : 3 joueurs différents
      return '<div class="roi-record"><h4>' + esc(titre) + "</h4><ol>" + top.map((x) => "<li><b>" + esc(nomDe(x.id)) + "</b> : " + esc(txt(x))
        + ' <span class="muted">(' + esc(court(x.date)) + ")</span></li>").join("") + "</ol></div>";
    }).join("") + "</div>";
  }

  /* ---------- Badges, Marathonien du mois, le plus sociable (01/12/2026) ---------- */
  const SEUIL_TOMBEUR = 200;
  const BADGES = [
    ["fidele", "🗓️", "Fidèle", "présent à tous les lundis d’un mois"],
    ["marathon", "🏃", "Marathon", "au moins 10 matchs en une soirée"],
    ["globe", "🌍", "Globe-trotter", "au moins 15 adversaires différents"],
    ["invaincu", "🛡️", "Invaincu", "une soirée sans défaite (3 victoires au moins)"],
    ["tombeur", "⭐", "Tombeur", "un exploit de plus de " + SEUIL_TOMBEUR + " points virtuels"],
  ];
  const nomDuMois = (m) => new Date(m + "-15T12:00:00").toLocaleDateString("fr-FR", { month: "long", year: "numeric" });

  function adversairesDe() {
    const adv = {};
    for (const m of DATA.matches) {
      (adv[m.winner] || (adv[m.winner] = new Set())).add(m.loser);
      (adv[m.loser] || (adv[m.loser] = new Set())).add(m.winner);
    }
    return adv;
  }

  // {id: {fidele: [mois…], marathon: n, globe: 1, invaincu: n, tombeur: n}}
  function badges() {
    const res = {}, b = (id) => res[id] || (res[id] = {});
    const feuilles = DATA.sheets.slice().sort(parDate), mois = {};
    for (const f of feuilles) (mois[f.date.slice(0, 7)] || (mois[f.date.slice(0, 7)] = [])).push(new Set(presentsDe(f)));
    for (const [m, listes] of Object.entries(mois)) {
      if (listes.length < 2) continue;
      for (const id of listes[0]) if (listes.every((s) => s.has(id))) (b(id).fidele || (b(id).fidele = [])).push(m);
    }
    for (const [id, s] of Object.entries(soireesDe())) {
      const marathon = s.filter((x) => x.v + x.d >= 10).length, invaincu = s.filter((x) => x.v >= 3 && x.d === 0).length;
      if (marathon) b(id).marathon = marathon;
      if (invaincu) b(id).invaincu = invaincu;
    }
    for (const [id, a] of Object.entries(adversairesDe())) if (a.size >= 15) b(id).globe = 1;
    for (const e of duels()) if (e.ecart >= SEUIL_TOMBEUR) b(e.gagnant).tombeur = (b(e.gagnant).tombeur || 0) + 1;
    return res;
  }

  const badgeTexte = (cle, val) => {
    const [, icone, nom] = BADGES.find((x) => x[0] === cle);
    if (cle === "fidele") return icone + " " + nom + " (" + val.map(nomDuMois).join(", ") + ")";
    return icone + " " + nom + (typeof val === "number" && val > 1 ? " ×" + val : "");
  };

  function sectionBadges() {
    if (!$("roiStatsBadges")) return;
    const tous = badges();
    $("roiStatsBadges").innerHTML = '<div class="roi-records">' + BADGES.map(([cle, icone, nom, regle]) => {
      const qui = Object.keys(tous).filter((id) => tous[id][cle]).sort((a, c) => {
        const va = tous[a][cle], vc = tous[c][cle], n = (v) => (Array.isArray(v) ? v.length : v);
        return n(vc) - n(va) || nomDe(a).localeCompare(nomDe(c), "fr");
      });
      return '<div class="roi-record"><h4>' + icone + " " + esc(nom) + '</h4><p class="muted" style="margin:0 0 6px">' + esc(regle) + "</p>"
        + (qui.length ? "<p style=\"margin:0\">" + qui.map((id) => {
          const v = tous[id][cle], n = Array.isArray(v) ? v.length : v;
          return "<b>" + esc(nomDe(id)) + "</b>" + (n > 1 ? " ×" + n : "");
        }).join(" · ") + "</p>" : '<p class="muted" style="margin:0">Personne pour l’instant.</p>') + "</div>";
    }).join("") + "</div>";
  }

  // Badges dans la fiche joueur (onglet Fiche joueur), refaits à chaque changement de joueur
  function badgesFiche() {
    const zone = $("roiBadgesJoueur"), id = $("playerSelect") && $("playerSelect").value;
    if (!zone || !id) return;
    const mes = badges()[id] || {};
    const liste = BADGES.filter(([cle]) => mes[cle]).map(([cle]) => '<span class="roi-badge">' + esc(badgeTexte(cle, mes[cle])) + "</span>");
    zone.innerHTML = liste.length ? "<h3>Badges</h3><p>" + liste.join(" ") + "</p>" : "";
  }

  // Le Marathonien du mois : le plus de points du mois (barème de la compétition), puis le plus de matchs
  function marathonienDuMois() {
    if (!$("roiStatsMois")) return;
    const feuilles = DATA.sheets.slice().sort(parDate), mois = [...new Set(feuilles.map((f) => f.date.slice(0, 7)))].reverse();
    const fin = derniere(), html = mois.map((m) => {
      const dates = feuilles.filter((f) => f.date.slice(0, 7) === m).map((f) => f.date), t = {};
      for (const d of dates) for (const r of stats(d)) {
        const x = t[r.id] || (t[r.id] = { id: r.id, points: 0, matchs: 0 });
        x.points += r.points; x.matchs += r.wins + r.losses;
      }
      const lignes = Object.values(t), top = lignes.slice().sort((a, b) => b.points - a.points || b.matchs - a.matchs || nomDe(a.id).localeCompare(nomDe(b.id), "fr")).slice(0, 3);
      const plusMatchs = lignes.slice().sort((a, b) => b.matchs - a.matchs || b.points - a.points)[0];
      const enCours = m === fin.slice(0, 7);
      return '<div class="roi-record"><h4>🏆 ' + esc(nomDuMois(m)) + ' <span class="muted">(' + dates.length + (dates.length > 1 ? " lundis" : " lundi") + ")</span></h4><ol>"
        + top.map((x) => "<li><b>" + esc(nomDe(x.id)) + "</b> : " + x.points + " points, " + x.matchs + " matchs</li>").join("") + "</ol>"
        + (plusMatchs ? '<p class="muted" style="margin:6px 0 0">Le plus de matchs : ' + esc(nomDe(plusMatchs.id)) + " (" + plusMatchs.matchs + ")</p>" : "")
        + (enCours && moisEnCours(m) ? '<p class="muted" style="margin:4px 0 0">Mois en cours : rien n’est joué d’avance.</p>' : "") + "</div>";
    }).join("");
    $("roiStatsMois").innerHTML = '<p class="muted">Le plus de points du mois (barème de la compétition), puis le plus de matchs.</p><div class="roi-records">' + html + "</div>";
  }
  const moisEnCours = (m) => lundisPrevus().some((l) => l.date.slice(0, 7) === m && l.date > derniere() && !l.exclu);

  // Le plus sociable : le nombre d'adversaires différents affrontés
  function sociable() {
    if (!$("roiStatsSociable")) return;
    const adv = adversairesDe(), joueurs = Object.keys(adv), total = joueurs.length - 1;
    const ids = joueurs.sort((a, b) => adv[b].size - adv[a].size || nomDe(a).localeCompare(nomDe(b), "fr"));
    const rang = (id) => 1 + ids.filter((x) => adv[x].size > adv[id].size).length;
    $("roiStatsSociable").innerHTML = '<p class="muted">Adversaires différents affrontés depuis le ' + esc(court(DATA.sheets.slice().sort(parDate)[0].date))
      + ", sur " + total + " autres joueurs.</p>" + tableauHtml(["Rang", "Joueur", "Adversaires différents"], ids.map((id) =>
        [cls(id), [rang(id), nomCell(id), "<b>" + adv[id].size + "</b> (" + pct(adv[id].size, total) + ")"]]));
  }

  /* ---------- Onglet « Calendrier » (01/12/2026) : lundis de la saison, soirées bonus, fin des périodes ----------
     Calendrier du club (guide de reprise) : périodes, soirées bonus ; pas de séance pendant les vacances scolaires
     (zone C) ni les lundis fériés : sous réserve des annonces du club. À mettre à jour ici si le club change une date. */
  const CALENDRIER = {
    periodes: [["Période 1", "2026-09-21", "2026-12-18"], ["Période 2", "2027-01-04", "2027-02-05"],
               ["Période 3", "2027-02-22", "2027-04-02"], ["Période 4", "2027-04-19", "2027-06-04"]],
    bonus: ["2026-11-16", "2027-01-11", "2027-02-22", "2027-03-22", "2027-04-19", "2027-05-24"],
    exclus: { "2026-10-19": "vacances de la Toussaint", "2026-10-26": "vacances de la Toussaint",
              "2027-03-29": "lundi de Pâques", "2027-05-17": "lundi de Pentecôte" },
  };

  function lundisPrevus() {
    const res = [], cal = DATA.calendrier || CALENDRIER;
    for (const [nom, debut, fin] of cal.periodes) {
      const d = new Date(debut + "T12:00:00");
      d.setDate(d.getDate() + ((8 - d.getDay()) % 7));  // premier lundi de la période
      for (; d.toISOString().slice(0, 10) <= fin; d.setDate(d.getDate() + 7)) {
        const iso = d.toISOString().slice(0, 10);
        res.push({ date: iso, periode: nom, bonus: cal.bonus.includes(iso), exclu: cal.exclus[iso] || "" });
      }
    }
    return res;
  }

  function calendrier() {
    const zone = $("roiCalendrier");
    if (!zone) return;
    const cal = DATA.calendrier || CALENDRIER, lundis = lundisPrevus(), dernier = derniere(), suivi = DATA.sheets.slice().sort(parDate)[0].date;
    const joues = Object.fromEntries(soirees().map((l) => [l.date, l]));
    const avenir = lundis.filter((l) => l.date > dernier && !l.exclu), prochain = avenir[0];
    const periode = prochain ? cal.periodes.find((p) => p[0] === prochain.periode) : null;
    const restants = prochain ? avenir.filter((l) => l.periode === prochain.periode).length : 0;
    const bonusAvenir = avenir.find((l) => l.bonus);
    let html = '<div class="metrics">' + (prochain ? metric(court(prochain.date) + (prochain.bonus ? " ★" : ""), "prochain lundi" + (prochain.bonus ? " (soirée bonus)" : "")) : "")
      + (periode ? metric(restants, (restants > 1 ? "lundis restants" : "lundi restant") + " dans la " + periode[0].toLowerCase() + " (fin le " + court(periode[2]) + ")") : "")
      + (bonusAvenir ? metric(court(bonusAvenir.date) + "/" + bonusAvenir.date.slice(2, 4), "prochaine soirée bonus") : "") + "</div>";
    html += '<p class="muted">✓ joué · ★ soirée bonus · ✕ pas de séance · le prochain lundi est encadré. Pas de séance pendant les vacances '
      + "scolaires ni les lundis fériés, sous réserve des annonces du club. Résultats suivis ici depuis le " + esc(court(suivi)) + ".</p>";
    for (const [nom, debut, fin] of cal.periodes) {
      const ls = lundis.filter((l) => l.periode === nom), nb = ls.filter((l) => !l.exclu).length;
      html += "<h3>" + esc(nom) + ' <span class="muted" style="font-weight:400;font-size:15px">du ' + esc(date(debut)) + " au " + esc(date(fin))
        + " · " + nb + " lundis</span></h3><div class=\"roi-jours\">" + ls.map((l) => {
          const j = joues[l.date], cls2 = ["roi-jour", l.exclu ? "exclu" : j ? "joue" : l.date < suivi ? "avant" : "", l === prochain ? "prochain" : "", l.bonus ? "bonus" : ""].join(" ");
          const detail = l.exclu ? l.exclu : j ? j.participants + " joueurs · " + j.matchs + " matchs" : l.date < suivi ? "avant le suivi" : l === prochain ? "prochain lundi" : "à venir";
          return '<div class="' + cls2 + '"><b>' + (l.exclu ? "✕ " : j ? "✓ " : "") + esc(court(l.date)) + (l.bonus ? " ★" : "") + "</b><small>" + esc(detail) + "</small></div>";
        }).join("") + "</div>";
    }
    zone.innerHTML = html;
  }

  /* ---------- Onglet « Par période » (01/12/2026, /mardi/ seulement) ----------
     L'onglet Classement reste le classement unique de tous les lundis ; ici, le même calcul limité aux lundis d'une
     période du calendrier. */
  let periodeChoisie = null;
  function classementPeriodes() {
    const zone = $("roiPeriodes");
    if (!zone) return;
    const cal = DATA.calendrier || CALENDRIER, feuilles = DATA.sheets.slice().sort(parDate), suivi = feuilles[0].date;
    const dansPeriode = (p) => feuilles.filter((f) => f.date >= p[1] && f.date <= p[2]);
    const enCours = cal.periodes.find((p) => p[1] <= derniere() && derniere() <= p[2]) || cal.periodes[0];
    const p = cal.periodes.find((x) => x[0] === periodeChoisie) || enCours;
    let html = '<div class="roi-aller">' + cal.periodes.map((x) => '<button type="button" data-periode="' + esc(x[0]) + '"'
      + (x === p ? ' class="primary"' : "") + ">" + esc(x[0]) + "</button>").join("") + "</div>";
    const fs = dansPeriode(p), restants = lundisPrevus().filter((l) => l.periode === p[0] && !l.exclu && l.date > derniere()).length;
    html += '<p class="muted">' + esc(p[0]) + " : du " + esc(date(p[1])) + " au " + esc(date(p[2])) + " · " + fs.length
      + (fs.length > 1 ? " lundis joués" : " lundi joué") + (restants ? " · " + restants + (restants > 1 ? " lundis restants" : " lundi restant") : "") + ".";
    if (p[1] < suivi) html += " Résultats suivis depuis le " + esc(date(suivi)) + " : les lundis d’avant ne sont pas dans ce tableau (ils sont dans le classement officiel estimé).";
    html += " Le classement unique de tous les lundis est dans l’onglet Classement.</p>";
    if (!fs.length) {
      zone.innerHTML = html + '<p class="notice">Période pas encore commencée.</p>';
      return;
    }
    const t = {}, normaux = soireesDe();
    for (const f of fs) for (const r of stats(f.date)) {
      const x = t[r.id] || (t[r.id] = { id: r.id, points: 0, v: 0, d: 0, lundis: 0, normaux: 0 });
      x.points += r.points; x.v += r.wins; x.d += r.losses; x.lundis += r.presence;
    }
    for (const [id, s] of Object.entries(normaux)) if (t[id]) t[id].normaux = s.filter((x) => fs.some((f) => f.date === x.date)).reduce((a, x) => a + x.points, 0);
    const lignes = Object.values(t).filter((x) => x.points > 0 || x.v + x.d > 0)
      .sort((a, b) => b.points - a.points || nomDe(a.id).localeCompare(nomDe(b.id), "fr"));
    const rang = (x) => 1 + lignes.filter((y) => y.points > x.points).length;
    html += tableauHtml(["Rang", "Joueur", "Points", "Moy", "Lundis", "Matchs", "V", "D", "%V"], lignes.map((x) => [cls(x.id), [rang(x), nomCell(x.id),
      "<b>" + x.points + "</b>", x.lundis ? esc(nombre(x.normaux / x.lundis, 1, 1)) : "—", x.lundis, x.v + x.d, x.v, x.d,
      x.v + x.d ? Math.round(100 * x.v / (x.v + x.d)) : "—"]]))
      + '<p class="muted">Moy : points par présence, chaque soirée bonus ramenée au barème normal. Rangs ex æquo à égalité de points.</p>';
    zone.innerHTML = html;
  }

  /* ---------- Onglet « Classement interactif » (02/12/2026) ----------
     Chaque match du lundi compté comme un vrai match de championnat de France : barème FFTT, coefficient 1, écart
     entre les points virtuels des deux joueurs CE lundi-là (DATA.virtualPoints : relevé au soir de chaque lundi), pas
     leur classement interactif. Classement interactif = points virtuels du jour (dernier relevé) + total gagné ou
     perdu les lundis depuis le premier lundi suivi, jamais remis à zéro. Sans points virtuels (non licencié, pas
     trouvé) : 500 points, comme un nouveau licencié. Même calcul que roi_du_lundi.classement_interactif (Python). */
  // (écart maximum exclu, victoire normale, défaite normale, victoire anormale, défaite anormale) : resultats.BAREME
  const BAREME_FFTT = [[25, 6, -5, 6, -5], [50, 5.5, -4.5, 7, -6], [100, 5, -4, 8, -7], [150, 4, -3, 10, -8], [200, 3, -2, 13, -10],
                       [300, 2, -1, 17, -12.5], [400, 1, -0.5, 22, -16], [500, 0.5, 0, 28, -20], [null, 0, 0, 40, -29]];
  const SANS_VIRTUEL = 500;
  const arrondi = (v) => Math.round(v * 100) / 100;
  const pts = (v) => nombre(v, 2);  // 914,75 / 963,25 / 500
  const pm = (v) => { const r = arrondi(v); return (r > 0 ? "+" : r < 0 ? "−" : "") + nombre(Math.abs(r), 2); };  // +48,5 / −121
  let joueurInteractif = null, listeInteractif = [];
  // Tri du tableau (02/12/2026) : clic sur un titre ; un second clic inverse. Chiffres : le plus grand d'abord.
  // (valeur, sens du premier clic, titre, titre court sur téléphone)
  const TRI_INTERACTIF = { rang: [(x) => x.rank, 1, "Rang", "Pos"], joueur: [(x) => nomDe(x.id), 1, "Joueur", "Joueur"],
    interactif: [(x) => x.interactif, -1, "Interactif", "Int."], lundis: [(x) => x.gains, -1, "Lundis", "Lun."],
    virtuel: [(x) => x.virtuel, -1, "Virtuel", "Virt."], matchs: [(x) => x.matchs, -1, "Matchs", "NB"] };
  let triInteractif = { cle: "rang", sens: 1 };

  function pointsPartie(moi, lui, victoire) {
    const ecart = Math.abs(moi - lui), l = BAREME_FFTT.find((x) => x[0] === null || ecart < x[0]);
    return victoire ? (moi >= lui ? l[1] : l[3]) : (moi <= lui ? l[2] : l[4]);
  }

  function interactif() {
    const pv = pointsVirtuels(), v = (id, jour) => { const x = pv(id, jour); return x === null ? SANS_VIRTUEL : x; };
    const lundis = DATA.sheets.map((f) => f.date).sort(), fin = "9999-12-31", j = {};
    const joueur = (id, jour) => {
      const x = j[id] || (j[id] = { id, gains: 0, matchs: 0, v: 0, d: 0, parLundi: {}, detail: [], premier: jour });
      if (jour < x.premier) x.premier = jour;
      return x;
    };
    for (const f of DATA.sheets) for (const id of f.ids) if (id && id !== "CANCEL") joueur(id, f.date);
    for (const m of sportMatches().slice().sort(parDate)) {
      const vg = v(m.winner, m.date), vp = v(m.loser, m.date);
      for (const [id, adv, moi, lui, gagne] of [[m.winner, m.loser, vg, vp, true], [m.loser, m.winner, vp, vg, false]]) {
        const x = joueur(id, m.date), g = pointsPartie(moi, lui, gagne);
        x.gains += g; x.matchs++; if (gagne) x.v++; else x.d++;
        x.parLundi[m.date] = (x.parLundi[m.date] || 0) + g;
        x.detail.push({ date: m.date, adv, moi, lui, gagne, g });
      }
    }
    const liste = Object.values(j).map((x) => {
      let cumul = 0;
      const courbe = lundis.filter((d) => d >= x.premier).map((d) => {
        cumul += x.parLundi[d] || 0;
        return { date: d, virtuel: v(x.id, d), interactif: arrondi(v(x.id, d) + cumul) };
      });
      return { ...x, gains: arrondi(x.gains), virtuel: v(x.id, fin), sansVirtuel: pv(x.id, fin) === null,
               interactif: arrondi(v(x.id, fin) + x.gains), courbe };
    }).sort((a, b) => b.interactif - a.interactif || nomDe(a.id).localeCompare(nomDe(b.id), "fr"));
    for (const x of liste) {
      x.rank = 1 + liste.filter((y) => y.interactif > x.interactif).length;
      x.rangVirtuel = 1 + liste.filter((y) => y.virtuel > x.virtuel).length;
    }
    return liste;
  }

  function ongletInteractif() {
    const zone = $("roiInteractif");
    if (!zone) return;
    const liste = interactif(), avec = liste.filter((x) => x.matchs), lundis = DATA.sheets.map((f) => f.date).sort();
    if (!joueurInteractif || !liste.some((x) => x.id === joueurInteractif)) {
      joueurInteractif = !LEGER && liste.some((x) => x.id === "GG") ? "GG" : (liste[0] || {}).id;
    }
    const plus = avec.slice().sort((a, b) => b.gains - a.gains)[0], moins = avec.slice().sort((a, b) => a.gains - b.gains)[0];
    let soiree = null;
    for (const x of avec) for (const [d, g] of Object.entries(x.parLundi)) if (!soiree || g > soiree.g) soiree = { id: x.id, d, g };
    let html = '<p class="muted">Chaque match du lundi est compté comme un vrai match de championnat de France (barème de la FFTT, '
      + "coefficient 1), avec l’écart entre les points virtuels des deux joueurs ce lundi-là. <b>Classement interactif = points "
      + "virtuels du jour + points gagnés ou perdus les lundis</b> depuis le " + esc(date(lundis[0])) + ". Les vrais matchs de "
      + "la semaine font bouger les points virtuels ; les lundis, eux, s’ajoutent par-dessus.</p>";
    html += '<div class="metrics">' + metric(sportMatches().length, "matchs comptés")
      + (plus ? metric(pm(plus.gains), "plus gros gain : " + nomDe(plus.id)) : "")
      + (moins && moins.gains < 0 ? metric(pm(moins.gains), "plus grosse perte : " + nomDe(moins.id)) : "")
      + (soiree ? metric(pm(soiree.g), "meilleure soirée : " + nomDe(soiree.id) + " (" + court(soiree.d) + ")") : "") + "</div>";
    listeInteractif = liste;
    html += '<div id="roiInterTableau">' + tableauInteractif() + "</div>";
    html += '<p class="muted">Cliquer sur le titre d’une colonne pour trier (un second clic inverse l’ordre). '
      + '<span class="roi-court">Pos : position, Int. : interactif, Lun. : points des lundis, Virt. : virtuel, NB : nombre de matchs ; '
      + "prénom et initiale du nom (noms complets sur ordinateur). </span>"
      + "Rang : ▲ ou ▼ places gagnées ou perdues par rapport au classement des seuls points virtuels. "
      + "Lundis : total gagné ou perdu les lundis. Virtuel : points virtuels du jour (classement virtuel du club)."
      + (liste.some((x) => x.sansVirtuel) ? " * Sans points virtuels (pas de licence trouvée) : 500 points, comme un nouveau licencié." : "") + "</p>";
    html += '<h3>Lundi après lundi</h3><div class="toolbar"><label>Joueur <select id="roiInterJoueur">'
      + liste.slice().sort((a, b) => nomDe(a.id).localeCompare(nomDe(b.id), "fr")).map((x) => '<option value="' + esc(x.id) + '"'
        + (x.id === joueurInteractif ? " selected" : "") + ">" + esc(nomDe(x.id)) + "</option>").join("") + "</select></label></div>"
      + '<div id="roiInterCourbe" class="roi-courbe"></div><div id="roiInterDetail"></div>';
    html += "<h3>Lundi contre compétition</h3>" + lundiContreCompetition(avec);
    zone.innerHTML = html;
    joueurChoisi(liste);
  }

  /* Téléphone (02/12/2026) : « Paul M. », prénom et initiale du nom (le nom est en majuscules : « Paul MARTIN »,
     « Anne-Lise DURAND ») ; deux joueurs au même prénom et à la même initiale : plus de lettres (« Marc Gu. » /
     « Marc Go. »). Sans nom en majuscules : premier mot = prénom, la suite = nom. */
  function nomsCourts(ids) {
    const maj = (m) => /\p{L}/u.test(m) && m === m.toLocaleUpperCase("fr");
    const p = ids.map((id) => {
      const mots = nomDe(id).trim().split(/\s+/);
      let prenom = mots.filter((m) => !maj(m)), nom = mots.filter(maj);
      if (!prenom.length || !nom.length) { prenom = mots.slice(0, 1); nom = mots.slice(1); }
      return { id, prenom: prenom.join(" "), nom: nom.join("").replace(/[^\p{L}]/gu, "") };
    });
    const res = {}, bas = (s) => s.toLocaleLowerCase("fr");
    for (const x of p) {
      let n = 1;
      while (n < x.nom.length && p.some((y) => y !== x && y.prenom === x.prenom && bas(y.nom) !== bas(x.nom)
             && bas(y.nom.slice(0, n)) === bas(x.nom.slice(0, n)))) n++;
      const debut = x.nom.slice(0, n);
      res[x.id] = x.nom ? x.prenom + " " + debut.charAt(0).toLocaleUpperCase("fr") + bas(debut.slice(1)) + "." : x.prenom;
    }
    return res;
  }

  // Places gagnées ou perdues, serrées (« ▲2 ») : la colonne du rang reste étroite sur téléphone
  const flecheCourte = (k) => k > 0 ? '<span class="roi-monte">▲' + k + "</span>" : k < 0 ? '<span class="roi-baisse">▼' + (-k) + "</span>"
    : '<span class="muted">=</span>';

  // Une ligne par joueur : le rang et, à côté, les places gagnées ou perdues sur le classement des seuls virtuels
  function tableauInteractif() {
    const [cle, sensDefaut] = [triInteractif.cle, triInteractif.sens], f = TRI_INTERACTIF[cle][0];
    const lignes = listeInteractif.slice().sort((a, b) => {
      const va = f(a), vb = f(b), c = typeof va === "string" ? va.localeCompare(vb, "fr") : va - vb;
      return sensDefaut * c || a.rank - b.rank || nomDe(a.id).localeCompare(nomDe(b.id), "fr");
    });
    const courts = nomsCourts(listeInteractif.map((x) => x.id));
    return '<div class="scroll"><table class="roi-tableau"><thead><tr>' + Object.entries(TRI_INTERACTIF).map(([k, [, , titre, court]]) => {
      const actif = k === cle, nom = court === titre ? esc(titre)
        : '<span class="roi-long">' + esc(titre) + '</span><span class="roi-court" aria-hidden="true">' + esc(court) + "</span>";
      return "<th" + (actif ? ' aria-sort="' + (sensDefaut > 0 ? "ascending" : "descending") + '"' : "") + '><button type="button" data-tri="'
        + k + '" title="Trier par ' + esc(titre.toLowerCase()) + '">' + nom + (actif ? (sensDefaut > 0 ? " ▴" : " ▾") : "") + "</button></th>";
    }).join("") + "</tr></thead><tbody>" + lignes.map((x) => '<tr class="' + cls(x.id) + '"><td>' + x.rank + " " + flecheCourte(x.rangVirtuel - x.rank)
      + '</td><td><b><span class="roi-long">' + esc(nomDe(x.id)) + '</span><span class="roi-court">' + esc(courts[x.id]) + "</span></b>"
      + "</td><td><b>" + esc(pts(x.interactif)) + "</b></td><td>" + couleurSigne(x.gains, esc(pm(x.gains)))
      + "</td><td>" + esc(pts(x.virtuel)) + (x.sansVirtuel ? " *" : "") + "</td><td>" + x.matchs + "</td></tr>").join("") + "</tbody></table></div>";
  }

  function trierInteractif(cle) {
    triInteractif = { cle, sens: triInteractif.cle === cle ? -triInteractif.sens : TRI_INTERACTIF[cle][1] };
    const zone = $("roiInterTableau");
    if (zone) zone.innerHTML = tableauInteractif();
  }

  function joueurChoisi(liste) {
    const x = (liste || interactif()).find((y) => y.id === joueurInteractif);
    if (!x) return;
    graphique($("roiInterCourbe"), { dates: x.courbe.map((c) => c.date), bonus: x.courbe.map((c) => (DATA.sheets.find((f) => f.date === c.date) || {}).win > 2),
      unite: "points", decimales: 2, libre: true, min: Math.min(...x.courbe.flatMap((c) => [c.virtuel, c.interactif])),
      series: [{ nom: "Classement interactif", couleur: PALETTE[0], valeurs: x.courbe.map((c) => c.interactif) },
               { nom: "Points virtuels", couleur: PALETTE[1], valeurs: x.courbe.map((c) => c.virtuel) }] });
    let html = "<h4>Match par match</h4>";
    const jours = [...new Set(x.detail.map((m) => m.date))].sort();
    if (!jours.length) html += '<p class="muted">Pas encore de match retenu.</p>';
    for (const d of jours) {
      const ms = x.detail.filter((m) => m.date === d);
      html += "<p><b>Lundi " + esc(date(d)) + "</b> · virtuel " + esc(pts(ms[0].moi)) + " · " + couleurSigne(x.parLundi[d], "<b>" + esc(pm(x.parLundi[d])) + "</b>") + "</p>"
        + tableauHtml(["Adversaire", "Ses points", "Écart", "Résultat", "Points"], ms.map((m) => ["", [nomCell(m.adv), esc(pts(m.lui)),
          esc(pm(m.lui - m.moi)), m.gagne ? '<span class="roi-monte">Victoire</span>' : '<span class="roi-baisse">Défaite</span>',
          "<b>" + couleurSigne(m.g, esc(pm(m.g))) + "</b>"]]));
    }
    html += '<p class="muted">Écart : points virtuels de l’adversaire moins les siens ce lundi-là (positif : adversaire mieux classé). '
      + "Barème FFTT : contre mieux classé, la victoire rapporte plus et la défaite coûte moins.</p>";
    $("roiInterDetail").innerHTML = html;
  }

  function lundiContreCompetition(avec) {
    const c = DATA.competitionGains;
    if (!c || !c.points) return '<p class="muted">Points de compétition pas encore relevés.</p>';
    const lignes = avec.map((x) => {
      const [g, n] = c.points[x.id] || [0, 0];
      return { id: x.id, lundi: x.gains / x.matchs, n: x.matchs, total: x.gains, compet: n ? g / n : null, nc: n, gc: g };
    }).map((l) => ({ ...l, diff: l.compet === null ? null : l.lundi - l.compet }))
      .sort((a, b) => (a.diff === null) - (b.diff === null) || b.diff - a.diff || nomDe(a.id).localeCompare(nomDe(b.id), "fr"));
    const compares = lignes.filter((l) => l.diff !== null), haut = compares[0], bas = compares.at(-1);
    const parMatch = (v) => esc(pm(v)) + " / match";
    let html = '<p class="muted">Points gagnés ou perdus en moyenne par match depuis le ' + esc(date(c.depuis))
      + " : le lundi (comme ci-dessus) et en vraie compétition (championnat, critérium, tournois… avec leurs coefficients).</p>";
    if (haut && bas && haut !== bas) html += '<div class="metrics">' + metric(pm(haut.diff), "par match : plus à l’aise le lundi qu’en compétition : " + nomDe(haut.id))
      + metric(pm(bas.diff), "par match : plus à l’aise en compétition que le lundi : " + nomDe(bas.id)) + "</div>";
    html += tableauHtml(["Joueur", "Le lundi", "En compétition", "Différence"], lignes.map((l) => [cls(l.id), [nomCell(l.id),
      "<b>" + couleurSigne(l.lundi, parMatch(l.lundi)) + "</b><br><small>" + esc(pm(l.total)) + " en " + l.n + " match" + (l.n > 1 ? "s" : "") + "</small>",
      l.compet === null ? '<span class="muted">pas de match</span>' : "<b>" + couleurSigne(l.compet, parMatch(l.compet)) + "</b><br><small>"
        + esc(pm(l.gc)) + " en " + l.nc + " match" + (l.nc > 1 ? "s" : "") + "</small>",
      l.diff === null ? "—" : "<b>" + couleurSigne(l.diff, esc(pm(l.diff))) + "</b>"]]));
    return html;
  }

  // Vert : points gagnés, rouge : points perdus (mêmes couleurs que les tableaux de la page)
  const VERT = "#0a7d2c", ROUGE = "#b42318";
  const couleurGain = (v) => v >= 0.005 ? VERT : v <= -0.005 ? ROUGE : null;

  function imageInteractif() {
    // 02/12/2026 : Lundis en vert ou en rouge selon les points gagnés ou perdus les lundis ; Virtuel selon les points
    // gagnés ou perdus en vraie compétition depuis le premier lundi (DATA.competitionGains, comme « Lundi contre compétition »)
    const liste = interactif(), compet = (DATA.competitionGains || {}).points || {};
    const gainCompet = (p) => (compet[p.id] && compet[p.id][1] ? compet[p.id][0] : null);
    return tableau("Classement interactif", "au " + date(derniere()) + " · lundis comptés comme des matchs officiels", [
      { titre: "Rang", largeur: 80, rang: true },
      { titre: "Joueur", largeur: 0, align: "left", gras: true, valeur: (p) => p.name },
      { titre: "Interactif", largeur: 170, gras: true, valeur: (p) => pts(p.interactif) },
      { titre: "Lundis", largeur: 130, valeur: (p) => pm(p.gains), couleur: (p) => couleurGain(p.gains) },
      { titre: "Virtuel", largeur: 150, valeur: (p) => pts(p.virtuel) + (p.sansVirtuel ? " *" : ""),
        couleur: (p) => gainCompet(p) === null ? null : couleurGain(gainCompet(p)) },
      { titre: "Matchs", largeur: 104, valeur: (p) => p.matchs },
    ], liste.map((x) => ({ ...x, name: nomDe(x.id) })), [
      "Chaque match du lundi compté comme un match de championnat (barème FFTT, coef. 1),",
      "avec l'écart des points virtuels des deux joueurs ce lundi-là.",
      "Interactif = points virtuels du jour + points gagnés ou perdus les lundis (Lundis).",
      ...(DATA.competitionGains ? ["En vert, gagnés ; en rouge, perdus : Lundis, les lundis ; Virtuel, en compétition depuis le "
        + date(DATA.competitionGains.depuis).slice(0, 5) + "."] : ["En vert, points gagnés les lundis ; en rouge, perdus."]),
      ...(liste.some((x) => x.sansVirtuel) ? ["* Sans points virtuels : 500 points, comme un nouveau licencié."] : [])]);
  }

  function statistiques() {
    if (!$("roiStatsChiffres")) return;
    const etapes = [lundis.bind(null, soirees()), effetBonus, course, ecartLeader, evolutionRangs, sectionExploits, niveau, bilanTop5,
                    faceAFace, forme, records, assiduite, seriesSoirees, sectionBadges, marathonienDuMois, sociable];
    for (const f of etapes) {
      try { f(); } catch (e) { console.error("Statistiques :", e); }
    }
  }

  /* Image de l'onglet (téléchargeable avec les autres) : chiffres, participants, matchs, plus gros exploits */
  function courbeToile(g, x0, y0, w, h, dates, bonus, valeurs, titre) {
    ecrire(g, titre, x0, y0 + 18, w, 30, true, TEXTE);
    const top = y0 + 78, bas = y0 + h - 56, gauche = x0 + 56, droite = x0 + w - 60, n = dates.length;  // place des valeurs sous le titre
    const [ticks, haut] = graduations(Math.max(...valeurs)), X = (i) => gauche + (n > 1 ? i * (droite - gauche) / (n - 1) : (droite - gauche) / 2);
    const Y = (v) => top + (bas - top) * (1 - v / haut);
    for (const v of ticks) {
      g.fillStyle = GRILLE; g.fillRect(gauche, Math.round(Y(v)), droite - gauche, 2);
      ecrire(g, nombre(v), x0, Y(v), 46, 20, false, GRIS, "right");
    }
    const pas = Math.max(1, Math.ceil(n / Math.floor((droite - gauche) / 90)));
    dates.forEach((dt, i) => {
      if (i % pas && i !== n - 1) return;
      ecrire(g, court(dt), X(i) - 45, bas + 24, 90, 20, false, GRIS, "center");
      if (bonus[i]) ecrire(g, "bonus", X(i) - 45, bas + 46, 90, 17, false, GRIS, "center");
    });
    g.beginPath();
    valeurs.forEach((v, i) => (i ? g.lineTo(X(i), Y(v)) : g.moveTo(X(i), Y(v))));
    g.lineTo(X(n - 1), Y(0)); g.lineTo(X(0), Y(0)); g.closePath();
    g.fillStyle = "rgba(37,125,224,0.1)"; g.fill();
    g.beginPath();
    valeurs.forEach((v, i) => (i ? g.lineTo(X(i), Y(v)) : g.moveTo(X(i), Y(v))));
    g.strokeStyle = SERIE; g.lineWidth = 4; g.lineJoin = "round"; g.lineCap = "round"; g.stroke();
    valeurs.forEach((v, i) => {
      g.beginPath(); g.arc(X(i), Y(v), 9, 0, 2 * Math.PI); g.fillStyle = "#fff"; g.fill();
      g.beginPath(); g.arc(X(i), Y(v), 6.5, 0, 2 * Math.PI); g.fillStyle = SERIE; g.fill();
    });
    if (toutesLesValeurs(n, (droite - gauche) / 2)) {
      valeurs.forEach((v, i) => {
        const dessus = audessus(valeurs, i) || Y(v) + 30 > bas - 6;
        ecrire(g, nombre(v), i ? X(i) - 40 : X(i) + 4, dessus ? Y(v) - 24 : Y(v) + 28, 80, 24, true, TEXTE, i ? "center" : "left");
      });
      return;
    }
    const rec = valeurs.reduce((k, v, i) => (v > valeurs[k] ? i : k), 0);
    ecrire(g, nombre(valeurs[n - 1]), X(n - 1) + 14, Y(valeurs[n - 1]), 50, 24, true, TEXTE);
    if (rec !== n - 1) ecrire(g, nombre(valeurs[rec]), X(rec) - 40, Y(valeurs[rec]) - 24, 80, 24, true, TEXTE, "center");
  }

  function imageStatistiques() {
    const lignes = soirees(), n = lignes.length, ex = exploitsTries().slice(0, 3);
    const moy = (c) => n ? lignes.reduce((t, l) => t + l[c], 0) / n : 0;
    const rp = lignes.reduce((a, l) => (!a || l.participants > a.participants ? l : a), null), rm = lignes.reduce((a, l) => (!a || l.matchs > a.matchs ? l : a), null);
    const tuiles = [[n, "lundis joués"], [nombre(moy("participants")), "participants en moyenne"], [nombre(moy("matchs")), "matchs en moyenne"],
      [rp ? rp.participants : "—", "participants au plus" + (rp ? " (" + court(rp.date) + ")" : "")], [rm ? rm.matchs : "—", "matchs au plus" + (rm ? " (" + court(rm.date) + ")" : "")]];
    const hEx = ex.length ? 70 + ex.length * 96 : 0;
    const [c, g] = toile(150 + 24 + 2 * 150 + 20 + 2 * 380 + hEx + 120);
    let y = bandeau(g, "Statistiques", "du " + date(DATA.sheets[0].date) + " au " + date(derniere()) + " (" + n + " lundis)") + 24;
    tuiles.forEach(([v, l], i) => {
      const ligne = i < 3 ? 0 : 1, parLigne = ligne ? 2 : 3, k = ligne ? i - 3 : i, lw = (L - 2 * M - (parLigne - 1) * 16) / parLigne;
      const x = M + k * (lw + 16), yy = y + ligne * 150;
      g.fillStyle = "#f0f5fa"; g.beginPath(); g.roundRect(x, yy, lw, 134, 14); g.fill();
      ecrire(g, v, x + 22, yy + 50, lw - 44, 48, true, "#17446a");
      ecrire(g, l, x + 22, yy + 102, lw - 44, 22, false, TEXTE);
    });
    y += 300 + 20;
    const dates = lignes.map((l) => l.date), bonus = lignes.map((l) => l.bonus);
    courbeToile(g, M, y, L - 2 * M, 360, dates, bonus, lignes.map((l) => l.participants), "Participants chaque lundi");
    y += 380;
    courbeToile(g, M, y, L - 2 * M, 360, dates, bonus, lignes.map((l) => l.matchs), "Matchs chaque lundi");
    y += 380;
    if (ex.length) {
      ecrire(g, "⭐ Les plus gros exploits (points virtuels)", M, y + 24, L - 2 * M, 30, true, TEXTE);
      y += 60;
      ex.forEach((e, i) => {
        g.fillStyle = ["#fff6d8", "#f1f4f7", "#fbeee3"][i]; g.beginPath(); g.roundRect(M, y, L - 2 * M, 84, 14); g.fill();
        ecrire(g, ["🥇", "🥈", "🥉"][i], M + 16, y + 42, 50, 36, false, TEXTE);
        ecrire(g, "+" + nombre(e.ecart, 1, 1), M + 72, y + 30, 200, 30, true, "#17446a");
        ecrire(g, "lundi " + court(e.date), M + 72, y + 62, 200, 20, false, GRIS);
        ecrire(g, nomDe(e.gagnant) + " (" + nombre(e.pg, 1, 1) + ")", M + 280, y + 28, L - 2 * M - 296, 25, true, TEXTE);
        ecrire(g, "bat " + nomDe(e.perdant) + " (" + nombre(e.pp, 1, 1) + ")", M + 280, y + 60, L - 2 * M - 296, 23, false, TEXTE);
        y += 96;
      });
    }
    pied(g, y + 14, ["Participants : joueurs comptés présents. Matchs : rencontres retenues.",
                     "Exploit : victoire contre un joueur d'au moins " + SEUIL_EXPLOIT + " points virtuels de plus."]);
    return c;
  }

  let attente = null;
  window.addEventListener("resize", () => {
    clearTimeout(attente);
    attente = setTimeout(() => {
      if (!document.getElementById("stats").hidden) statistiques();
      if (document.getElementById("interactif") && !document.getElementById("interactif").hidden) joueurChoisi();
    }, 200);
  });

  window.roiImages = { afficher, imageClassement, imageOfficiel, imageComparaison, imageStatistiques, statistiques, soirees,
    badges, lundisPrevus, calendrier, classementPeriodes, interactif, ongletInteractif, imageInteractif, pointsPartie, trierInteractif, nomsCourts,
    officielDansLeTemps, duels, exploitsTries };
  document.addEventListener("click", (e) => {
    if (e.target.closest('[data-tab="images"]')) setTimeout(afficher, 0);
    if (e.target.closest('[data-tab="stats"]')) setTimeout(statistiques, 0);
    if (e.target.closest('[data-tab="calendrier"]')) setTimeout(calendrier, 0);
    if (e.target.closest('[data-tab="periodes"]')) setTimeout(classementPeriodes, 0);
    if (e.target.closest('[data-tab="interactif"]')) setTimeout(ongletInteractif, 0);
    const tri = e.target.closest("[data-tri]");
    if (tri) trierInteractif(tri.dataset.tri);
    const per = e.target.closest("[data-periode]");
    if (per) { periodeChoisie = per.dataset.periode; classementPeriodes(); }
    const aller = e.target.closest("[data-aller]");
    if (aller) document.getElementById(aller.dataset.aller).scrollIntoView({ behavior: "smooth", block: "start" });
    if (e.target.closest("#roiImagesTout")) {
      for (const a of document.querySelectorAll("#roiImagesListe a[download]")) a.click();
    }
  });
  if (!document.getElementById("images").hidden) afficher();
  if (!document.getElementById("stats").hidden) statistiques();
  if (document.getElementById("calendrier") && !document.getElementById("calendrier").hidden) calendrier();
  if (document.getElementById("interactif") && !document.getElementById("interactif").hidden) ongletInteractif();
  document.addEventListener("change", (e) => {
    if (e.target.id === "roiInterJoueur") { joueurInteractif = e.target.value; joueurChoisi(); }
  });
  // Fiche joueur : ses badges, refaits quand la fiche change (choix dans la liste ou clic sur un nom)
  const fiche = document.getElementById("playerMetrics");
  if (fiche) { new MutationObserver(badgesFiche).observe(fiche, { childList: true }); badgesFiche(); }
})();
