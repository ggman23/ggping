/* Roi du lundi : onglets « Images » et « Statistiques » (01/12/2026). Trois images pour le téléphone, dessinées dans la page
   avec les calculs de l'application elle-même (stats, officialStats, rank, sportStats…) : mêmes valeurs
   que les onglets. Ajouté à la page par ttvaires/roi_du_lundi.py (avec_images) ; aucune donnée ici.
   Les images restent dans la page de /mardi/ (mot de passe de /lundi/) : rien n'est publié ailleurs. */
(() => {
  "use strict";
  const L = 1080, M = 24, POLICE = "system-ui,-apple-system,'Segoe UI',Roboto,sans-serif";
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
    ecrire(g, "👑 Le Roi du lundi", M, 52, L - 2 * M, 46, true, "#ffffff");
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

  /* Tableau : colonnes [{titre, largeur (0 = le reste), align, valeur(p), gras}] ; lignes triées. */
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
      g.fillStyle = p.id === "GG" ? C.gg : i % 2 ? C.zebre : C.fond;
      g.fillRect(M, y, L - 2 * M, H);
      g.fillStyle = C.bord; g.fillRect(M, y + H - 1, L - 2 * M, 1);
      let x = M;
      for (const col of colonnes) {
        if (col.rang) pastille(g, p.rank, x + col.largeur / 2, y + H / 2, H);
        else ecrire(g, col.valeur(p), x + 12, y + H / 2 + 1, col.largeur - 24, 28, !!col.gras,
                    C.texte, col.align === "left" ? "left" : "center", 18);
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
      // Moy : soirée bonus ramenée au barème normal (onglet Classement, roi_du_lundi.CORRECTIONS)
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
    const off = officialStats(), joueurs = sportStats().filter((p) => p.matches > 0);
    const top = trier(off).map((o) => joueurs.find((p) => p.id === o.id)).filter(Boolean).slice(0, 5);
    const compte = {};
    for (const m of sportMatches()) compte[m.winner + "|" + m.loser] = (compte[m.winner + "|" + m.loser] || 0) + 1;
    const adv = joueurs.sort((a, b) => a.name.localeCompare(b.name, "fr"))
      .filter((o) => top.some((p) => (compte[p.id + "|" + o.id] || 0) + (compte[o.id + "|" + p.id] || 0) > 0));
    const H = 54, HE = 118, PREM = 300, col = (L - 2 * M - PREM) / Math.max(top.length, 1);
    const notes = ["Chaque case : victoires–défaites du joueur en haut de la colonne contre l'adversaire de la ligne.",
                   "Joueurs : les 5 premiers du classement officiel estimé. — : jamais rencontré. Case foncée : lui-même."];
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
      if (p.id === "GG") { g.fillStyle = "#2a6aa0"; g.fillRect(x, y, col, HE); }
      ecrire(g, matrixNicknames[p.id] || p.name.split(" ")[0], x + 6, y + 30, col - 12, 27, true, "#ffffff", "center", 18);
      ecrire(g, p.matches + " matchs", x + 6, y + 68, col - 12, 21, false, C.sousTitre, "center", 15);
      ecrire(g, nombre(p.rate) + " % V", x + 6, y + 96, col - 12, 21, false, C.sousTitre, "center", 15);
    });
    y += HE;
    adv.forEach((o, i) => {
      g.fillStyle = o.id === "GG" ? C.gg : i % 2 ? C.zebre : C.fond; g.fillRect(M, y, PREM, H);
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
  ];

  function afficher() {
    const zone = document.getElementById("roiImagesListe");
    if (!zone) return;
    const jour = derniere();
    zone.innerHTML = "";
    for (const [nom, titre, faire] of IMAGES) {
      const fig = document.createElement("figure");
      fig.className = "roi-image";
      try {
        const url = faire().toDataURL("image/png"), fichier = "Roi_du_lundi_" + nom + "_" + jour + ".png";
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

  /* ---------- Onglet « Statistiques » (01/12/2026) : participants et matchs de chaque lundi ----------
     Deux courbes (une mesure chacune, axe à partir de 0), valeur au dernier point et au record, bulle au doigt ou
     à la souris (trait vertical sur le lundi le plus proche), tableau de toutes les valeurs. */
  const SERIE = "#257de0", GRILLE = "#e3e8ee", TEXTE = "#1e293b", GRIS = "#52657a", NS = "http://www.w3.org/2000/svg";

  function soirees() {
    return DATA.sheets.slice().sort((a, b) => a.date.localeCompare(b.date)).map((s) => {
      const exclus = new Set(s.zeroPresence || []);
      return {
        date: s.date, bonus: s.win > 2,
        participants: s.ids.filter((i) => i && i !== "CANCEL" && !exclus.has(i)).length,
        matchs: DATA.matches.filter((m) => m.date === s.date).length,
      };
    });
  }

  function graduations(max) {  // 0 et des pas ronds (1, 2, 5 × 10^n), environ 4 lignes
    const brut = Math.max(max, 1) / 4, p = Math.pow(10, Math.floor(Math.log10(brut)));
    const pas = [1, 2, 5, 10].map((k) => k * p).find((k) => k >= brut);
    const haut = Math.ceil(Math.max(max, 1) / pas) * pas, t = [];
    for (let v = 0; v <= haut + 1e-9; v += pas) t.push(v);
    return [t, haut];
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

  function courbe(boite, lignes, cle, unite) {
    boite.textContent = "";
    if (!lignes.length) return;
    const L = Math.max(300, boite.clientWidth || 600), H = 250, g = 38, d = 40, h = 22, b = 46;
    const [ticks, haut] = graduations(Math.max(...lignes.map((l) => l[cle])));
    const n = lignes.length, large = L - g - d, x = (i) => g + (n > 1 ? i * large / (n - 1) : large / 2);
    const y = (v) => h + (H - h - b) * (1 - v / haut);
    const svg = noeud("svg", { width: L, height: H, viewBox: `0 0 ${L} ${H}`, role: "img", tabindex: 0,
      "aria-label": unite + " chaque lundi : " + lignes.map((l) => date(l.date).slice(0, 5) + " " + l[cle]).join(", ") }, boite);
    svg.style.display = "block";
    for (const v of ticks) {
      noeud("line", { x1: g, x2: L - d, y1: y(v), y2: y(v), stroke: GRILLE, "stroke-width": 1 }, svg);
      texte(svg, g - 8, y(v) + 4, nombre(v), { "text-anchor": "end" });
    }
    const pas = Math.max(1, Math.ceil(n / Math.max(1, Math.floor(large / 52))));
    lignes.forEach((l, i) => {
      if (i % pas && i !== n - 1) return;
      texte(svg, x(i), H - b + 20, date(l.date).slice(0, 5), { "text-anchor": "middle" });
      if (l.bonus) texte(svg, x(i), H - b + 36, "bonus", { "text-anchor": "middle", "font-size": 11 });
    });
    const trace = lignes.map((l, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(l[cle]).toFixed(1)}`).join("");
    noeud("path", { d: trace + `L${x(n - 1).toFixed(1)},${y(0)}L${x(0).toFixed(1)},${y(0)}Z`, fill: SERIE, "fill-opacity": 0.1 }, svg);
    noeud("path", { d: trace, fill: "none", stroke: SERIE, "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" }, svg);
    const repere = noeud("line", { y1: h, y2: H - b, stroke: "#9aa8b6", "stroke-width": 1, visibility: "hidden" }, svg);
    lignes.forEach((l, i) => noeud("circle", { cx: x(i), cy: y(l[cle]), r: 4.5, fill: SERIE, stroke: "#fff", "stroke-width": 2 }, svg));
    // Valeurs écrites : le dernier lundi et le record (s'il est ailleurs) ; les autres dans la bulle et le tableau
    const record = lignes.reduce((k, l, i) => (l[cle] > lignes[k][cle] ? i : k), 0);
    texte(svg, x(n - 1) + 8, y(lignes[n - 1][cle]) + 4, String(lignes[n - 1][cle]), { fill: TEXTE, "font-weight": 700, "font-size": 13 });
    if (record !== n - 1) texte(svg, x(record), y(lignes[record][cle]) - 10, String(lignes[record][cle]),
                                { fill: TEXTE, "font-weight": 700, "font-size": 13, "text-anchor": "middle" });
    const bulle = document.createElement("div");
    bulle.className = "roi-bulle";
    bulle.hidden = true;
    boite.append(bulle);
    const montrer = (i) => {
      const l = lignes[i];
      repere.setAttribute("x1", x(i)); repere.setAttribute("x2", x(i)); repere.setAttribute("visibility", "visible");
      bulle.textContent = "";
      const fort = document.createElement("b");
      fort.textContent = l[cle] + " " + unite.toLowerCase();
      bulle.append(fort, document.createTextNode("Lundi " + date(l.date) + (l.bonus ? " · soirée bonus" : "")));
      bulle.hidden = false;
      const lb = bulle.offsetWidth;
      bulle.style.left = Math.min(Math.max(0, x(i) - lb / 2), L - lb) + "px";
      bulle.style.top = Math.max(0, y(l[cle]) - bulle.offsetHeight - 14) + "px";
      courant = i;
    };
    const cacher = () => { repere.setAttribute("visibility", "hidden"); bulle.hidden = true; };
    let courant = n - 1;
    const zone = noeud("rect", { x: g, y: 0, width: large + d, height: H - b + 10, fill: "transparent" }, svg);
    const proche = (ev) => {
      const r = svg.getBoundingClientRect(), px = (ev.clientX - r.left) * L / r.width;
      let k = 0;
      lignes.forEach((_, i) => { if (Math.abs(x(i) - px) < Math.abs(x(k) - px)) k = i; });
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

  function statistiques() {
    const zone = document.getElementById("roiStatsChiffres");
    if (!zone) return;
    const lignes = soirees(), n = lignes.length;
    const moy = (cle) => n ? lignes.reduce((t, l) => t + l[cle], 0) / n : 0;
    const record = (cle) => lignes.reduce((a, l) => (!a || l[cle] > a[cle] ? l : a), null);
    const rp = record("participants"), rm = record("matchs");
    zone.innerHTML = metric(n, "lundis joués") + metric(nombre(moy("participants")), "participants en moyenne")
      + metric(nombre(moy("matchs")), "matchs en moyenne")
      + (rp ? metric(rp.participants, "participants au plus (" + date(rp.date).slice(0, 5) + ")") : "")
      + (rm ? metric(rm.matchs, "matchs au plus (" + date(rm.date).slice(0, 5) + ")") : "");
    courbe(document.getElementById("roiStatsParticipants"), lignes, "participants", "Participants");
    courbe(document.getElementById("roiStatsMatchs"), lignes, "matchs", "Matchs");
    document.getElementById("roiStatsTableau").innerHTML = '<div class="scroll"><table><thead><tr><th>Lundi</th>'
      + "<th>Participants</th><th>Matchs</th></tr></thead><tbody>"
      + lignes.map((l) => "<tr><td>" + esc(date(l.date)) + (l.bonus ? ' <span class="tag">bonus</span>' : "") + "</td><td>"
        + l.participants + "</td><td>" + l.matchs + "</td></tr>").join("")
      + "<tr><td><b>Moyenne</b></td><td><b>" + esc(nombre(moy("participants"))) + "</b></td><td><b>"
      + esc(nombre(moy("matchs"))) + "</b></td></tr></tbody></table></div>";
  }

  let attente = null;
  window.addEventListener("resize", () => {
    clearTimeout(attente);
    attente = setTimeout(() => { if (!document.getElementById("stats").hidden) statistiques(); }, 200);
  });

  window.roiImages = { afficher, imageClassement, imageOfficiel, imageComparaison, statistiques, soirees };
  document.addEventListener("click", (e) => {
    if (e.target.closest('[data-tab="images"]')) setTimeout(afficher, 0);
    if (e.target.closest('[data-tab="stats"]')) setTimeout(statistiques, 0);
    if (e.target.closest("#roiImagesTout")) {
      for (const a of document.querySelectorAll("#roiImagesListe a[download]")) a.click();
    }
  });
  if (!document.getElementById("images").hidden) afficher();
  if (!document.getElementById("stats").hidden) statistiques();
})();
