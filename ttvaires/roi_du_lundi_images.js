/* Roi du lundi : onglet « Images » (01/12/2026). Trois images pour le téléphone, dessinées dans la page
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

  window.roiImages = { afficher, imageClassement, imageOfficiel, imageComparaison };
  document.addEventListener("click", (e) => {
    if (e.target.closest('[data-tab="images"]')) setTimeout(afficher, 0);
    if (e.target.closest("#roiImagesTout")) {
      for (const a of document.querySelectorAll("#roiImagesListe a[download]")) a.click();
    }
  });
  if (!document.getElementById("images").hidden) afficher();
})();
