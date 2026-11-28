// Spoken commands for everything a finger can do on the screen that the model tools do not already cover
// (north up, look around, turn, panels, pick a route line, call rescue, take the photo, close ...).
// A short fixed list in English, German, French and Italian, matched on the phone without a model: these have to
// work every time, also in an emergency. Anything that does not match goes to the router and the specialists.
// Each match becomes one ui_action call, the same call a model could send.

const norm = (s) => s.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/ß/g, 'ss').replace(/[^a-z0-9 ]+/g, ' ').replace(/\s+/g, ' ').trim();
const NUM = { one: 1, first: 1, eins: 1, erste: 1, un: 1, une: 1, premiere: 1, uno: 1, prima: 1, two: 2, second: 2, zwei: 2, zweite: 2, deux: 2, deuxieme: 2, due: 2, seconda: 2, three: 3, third: 3, drei: 3, dritte: 3, trois: 3, troisieme: 3, tre: 3, terza: 3 };

// [action, pattern]. First match wins, so the specific ones come first.
const RULES = [
  ['stop_speaking', /^(stop|stop talking|be quiet|quiet|silence|stopp|ruhe|sei still|tais toi|silenzio|basta)$/],
  ['close', /^(please )?(close|go back|back|dismiss|cancel|hide (that|this|it)|close (that|this|it)|schliessen|zuruck|abbrechen|ferme|fermer|retour|annule|chiudi|indietro|annulla)$/],
  ['call_rescue', /\b(call|dial|phone|ruf|rufe|anrufen|appelle|appeler|chiama)\b.*\b(rescue|rega|help|emergency|ambulance|144|1414|112|rettung|notruf|hilfe|secours|urgences|soccorso|aiuto)\b|\b(rettung|notruf|rega) (an)?rufen\b/],
  ['read_report', /\bread\b.*\b(report|aloud|out)\b|\b(bericht|meldung) vorlesen\b|\blies\b.*\b(bericht|meldung|vor)\b|\blis\b.*\brapport\b|\bleggi\b.*\brapporto\b/],
  ['text_report', /\b(text|sms|message)\b.*\b(draft|report|rescue|it)\b|\bsend\b.*\b(text|sms|message)\b|\bsms\b.*\b(senden|schreiben|schicken)\b|\benvoie\b.*\b(sms|message)\b|\b(manda|invia)\b.*\b(sms|messaggio)\b/],
  ['take_photo', /\b(take|shoot|snap)\b.*\b(photo|picture|shot)\b|\bfoto\b.*\b(machen|aufnehmen|schiessen)\b|\bprends\b.*\bphoto\b|\b(scatta|fai)\b.*\bfoto\b/],
  ['retake_photo', /\b(check|try|take|look)\b.*\bagain\b|\bretake\b|\banother (photo|picture)\b|\bnoch ?(ein)?mal\b|\bencore une\b|\b(riprova|ancora una)\b/],
  ['open_camera', /\b(open|start|show)\b.*\bcamera\b|\bkamera\b.*\b(offnen|auf|starten)\b|\bouvre\b.*\b(camera|appareil)\b|\bapri\b.*\b(fotocamera|camera)\b/],
  ['select_route', /\b(option|route|line|number|linie|nummer|ligne|itineraire|numero|opzione|linea|percorso)\b (number |nummer |numero )?(one|two|three|1|2|3|eins|zwei|drei|un|une|deux|trois|uno|due|tre)\b|\b(the )?(first|second|third|erste|zweite|dritte|premiere|deuxieme|troisieme|prima|seconda|terza) (one|option|route|line|linie|route|ligne|opzione|linea)\b/],
  ['contours_off', /\b(hide|no|remove)\b.*\bcontours?\b|\bcontours? (lines? )?off\b|\bhohenlinien\b.*\b(aus|ausblenden|weg)\b|\b(masque|cache)\b.*\bcourbes\b|\bnascondi\b.*\bcurve\b/],
  ['contours_on', /\b(show|add)\b.*\bcontours?\b|\bcontours? (lines? )?on\b|\bhohenlinien\b|\bcourbes de niveau\b|\bcurve di livello\b/],
  ['start_route', /^(start|go|lets go|let s go|start (the )?(route|navigation)|take (this|that) (one|route|line)|go with (this|that) (one|route|line)|los|los geht s|route starten|navigation starten|c est parti|on y va|demarre|andiamo|partiamo|avvia)$/],
  ['open_routes', /^(navigate|navigation|open (the )?navigation|new (route|destination)|change (the )?(route|destination)|where to|navigation offnen|neues ziel|ziel andern|naviguer|nouvelle destination|naviga|nuova destinazione)$/],
  ['clear_route', /\b(end|stop|cancel|quit)\b.*\b(navigation|routes?)\b|\b(navigation|route)\b.*\b(beenden|abbrechen|stoppen)\b|\b(arrete|termine)\b.*\b(navigation|itineraire)\b|\b(ferma|termina)\b.*\b(navigazione|percorso)\b|\b(clear|remove|delete|hide)\b.*\b(routes?|lines?)\b|\b(routen?|linien?)\b.*\b(loschen|entfernen|ausblenden|weg)\b|\b(efface|supprime|enleve)\b.*\b(itineraires?|routes?|lignes?)\b|\b(cancella|rimuovi|togli)\b.*\b(percors[oi]|line[ae])\b/],
  ['north_up', /\bnorth\b.*\b(up|top)\b|\b(point|face|turn)\b.*\bnorth\b|\bnorden\b.*\boben\b|\bnach norden\b|\bnord en haut\b|\bvers le nord\b|\bnord in alto\b|\bverso nord\b/],
  ['look_around', /\blook around\b|\bthrough (the|my) phone\b|\bwhat can i see\b|\bumsehen\b|\bumschauen\b|\bschau\w*( dich| mich| uns)? um\b|\brundumblick\b|\bregarde(r)? autour\b|\bguarda(re|ti)? intorno\b/],
  ['map_view', /\b(back to|return to)\b.*\bmap\b|^(show|open) (me )?(the )?map$|\bmap view\b|\b(view|look) from above\b|\bzuruck zur karte\b|^karte (zeigen|anzeigen)$|\bansicht von oben\b|\bretour a la carte\b|\bvue du dessus\b|\btorna alla mappa\b|\bvista dall alto\b/],
  ['turn_left', /\b(turn|rotate|look|spin)\b.*\bleft\b|\b(nach )?links\b.*\b(drehen|schauen)\b|\bdreh\w*\b.*\blinks\b|\btourne\b.*\bgauche\b|\bgira\b.*\bsinistra\b/],
  ['turn_right', /\b(turn|rotate|look|spin)\b.*\bright\b|\b(nach )?rechts\b.*\b(drehen|schauen)\b|\bdreh\w*\b.*\brechts\b|\btourne\b.*\bdroite\b|\bgira\b.*\bdestra\b/],
  ['tilt_up', /\b(tilt|look)\b.*\bup\b|\bnach oben\b.*\b(schauen|kippen|neigen)\b|\bregarde\b.*\b(en haut|vers le haut)\b|\bguarda\b.*\b(in alto|su)\b/],
  ['tilt_down', /\b(tilt|look)\b.*\bdown\b|\bnach unten\b.*\b(schauen|kippen|neigen)\b|\bregarde\b.*\b(en bas|vers le bas)\b|\bguarda\b.*\b(in basso|giu)\b/],
  ['move_left', /\b(move|pan|go|scroll|slide)\b.*\bleft\b|\bkarte\b.*\bnach links\b|\b(deplace|va)\b.*\bgauche\b|\b(sposta|vai)\b.*\bsinistra\b/],
  ['move_right', /\b(move|pan|go|scroll|slide)\b.*\bright\b|\bkarte\b.*\bnach rechts\b|\b(deplace|va)\b.*\bdroite\b|\b(sposta|vai)\b.*\bdestra\b/],
  ['move_forward', /\b(move|pan|go|scroll|slide)\b.*\b(forward|ahead|up)\b|\bkarte\b.*\bnach (vorne|oben)\b|\b(avance|va)\b.*\b(avant|haut)\b|\b(sposta|vai)\b.*\b(avanti|su)\b/],
  ['move_back', /\b(move|pan|go|scroll|slide)\b.*\b(back|backward|backwards|down)\b|\bkarte\b.*\bnach (hinten|unten)\b|\brecule\b|\b(sposta|vai)\b.*\b(indietro|giu)\b/],
  ['open_layers', /\b(open|show)\b.*\blayers\b|\b(ebenen|layer)\b.*\b(offnen|zeigen|anzeigen)\b|\b(ouvre|montre)\b.*\bcouches\b|\b(apri|mostra)\b.*\b(livelli|strati)\b/],
  ['open_routes', /\b(open|show)\b.*\b(route options|route list|routes panel|the options)\b|\b(routenliste|routenoptionen)\b|\b(montre|ouvre)\b.*\boptions\b|\b(mostra|apri)\b.*\bopzioni\b/],
  ['expand_panel', /\bshow more\b|\bmore details?\b|\bexpand\b|\bfull (text|bulletin|details)\b|\bmehr (anzeigen|details|zeigen)\b|\bplus de details\b|\bpiu dettagli\b/],
];

// Text -> { name: 'ui_action', arguments } or null.
export function matchPhrase(text) {
  const t = norm(String(text || ''));
  if (!t) return null;
  const long = t.split(' ').length > 8; // a long sentence is a question for the models, not a button press
  for (const [action, re] of RULES) {
    if (!re.test(t) || (long && action !== 'call_rescue')) continue;
    const args = { action };
    if (action === 'select_route') {
      const w = t.split(' ').find((x) => NUM[x] || /^[123]$/.test(x));
      args.option = NUM[w] ?? Number(w);
    }
    if (action === 'call_rescue') args.option = /\b1414\b|\brega\b/.test(t) ? 1414 : /\b112\b/.test(t) ? 112 : 144;
    return { name: 'ui_action', arguments: args };
  }
  return null;
}

export const UI_ACTIONS = RULES.map((r) => r[0]);
