"""Sprachumschaltung für die Oberfläche.

NUTZER-AUFTRAG (Sitzung 12): "Es soll umschaltbar sein. Standard beim
Öffnen soll immer English sein. Oben einen Button 'Language' und da soll
man von English auf Deutsch wechseln können."

WIE ES AUFGEBAUT IST - und warum genau so:

* DER QUELLTEXT IST ENGLISCH. `t("Portfolio")` gibt auf Englisch schlicht
  den Schlüssel zurück, auf Deutsch den Eintrag aus dem Katalog. Damit ist
  das Fehlerbild bei einer vergessenen Übersetzung: es erscheint ENGLISCH.
  Andersherum (deutscher Quelltext, englischer Katalog) stünde bei jeder
  Lücke ein deutsches Wort in einer englischen Oberfläche - genau das,
  was ein englischsprachiger Nutzer nicht deuten kann.

* KEIN Qt-Übersetzungssystem (QTranslator/.ts/.qm). Das verlangt eine
  eigene Werkzeugkette (lupdate/lrelease) und passt schlecht zu den vielen
  f-Strings hier. Ein Wörterbuch ist für ~1'550 Texte völlig ausreichend
  und ohne Zusatzwerkzeug pflegbar.

* PLATZHALTER BLEIBEN AUSSERHALB. `t("Found {n} deals").format(n=3)` statt
  eines Katalogs voller fertiger Sätze - sonst müsste jede Zahl eine
  eigene Zeile im Katalog bekommen.

WER EINEN TEXT ERGÄNZT: englisch schreiben, in `t()` einpacken, deutschen
Eintrag in KATALOG nachtragen. Fehlt der Eintrag, erscheint Englisch -
kein Absturz, keine leere Beschriftung.
"""

SPRACHEN = {"en": "English", "de": "Deutsch"}

# ENGLISCH IST DER SCHLÜSSEL, Deutsch die Übersetzung.
KATALOG = {
    "de": {
        "waiting for new hangar data":
            "wartet auf neue Hangar-Daten",
        "Do not start anything here yet. Another plan has just started jobs, and EVE has not sent all hangars since then. Until that happens it looks as if {n} run(s) were missing. EVE sends new hangar data within about an hour, then this note disappears by itself. If something is really missing, the runs are shown here.":
            "Hier noch nichts starten. Ein anderer Bauplan hat gerade Jobs gestartet, und EVE hat seitdem noch nicht alle Hangare gemeldet. Solange sieht es so aus, als fehlten {n} Run(s). EVE schickt neue Hangar-Daten innerhalb von etwa einer Stunde, dann verschwindet dieser Hinweis von selbst. Fehlt wirklich etwas, stehen die Runs hier.",
        # ---- Navigation und Reiter ----
        "Portfolio": "Portfolio",
        "Shopping list": "Einkaufswagen",
        "Sell list": "Verkaufsliste",
        "Order update": "Order-Update",
        "Profits": "Gewinne",
        "Transactions": "Transaktionen",
        "Price history": "Kursverlauf",
        "Characters": "Charaktere",
        "Settings": "Einstellungen",
        "Daytrade": "Daytrade",
        "Swing Trade": "Swing Trade",
        "Industry": "Bauen",
        "Regional Trading": "Regional Trading",
        "Tools": "Werkzeuge",
        # ---- PI (Planetare Industrie, emm801) ----
        "PI": "PI",
        # ---- Frachter auffuellen (emm1370) ----
        "Fill up freighter":
            "Frachter auff\u00fcllen",
        "Raises the end product quantities until the last freight trip of the shopping list is as full as possible \u2013 in whole blueprint copies, most profit per m\u00b3 first. Shows a preview; nothing changes until you apply.":
            "Erh\u00f6ht die Mengen der Endprodukte, bis die letzte Frachtfahrt der Einkaufsliste m\u00f6glichst voll ist \u2013 in ganzen Blaupausen-Kopien, das Endprodukt mit dem meisten Gewinn je m\u00b3 zuerst. Zeigt eine Vorschau; ge\u00e4ndert wird erst mit \u00dcbernehmen.",
        "Fill up freighter is not possible yet:":
            "Frachter auff\u00fcllen geht noch nicht:",
        "The plan is frozen \u2013 unfreeze it first.":
            "Der Plan ist eingefroren \u2013 zuerst auftauen.",
        "\u201eCargo hold\u201c (m\u00b3 per trip) is 0 \u2013 enter the size of one freighter first.":
            '„Frachtraum“ (m³ je Fahrt) steht auf 0 – zuerst die Größe eines Frachters eintragen.',
        "Not available yet with several buy hubs \u2013 every hub has its own last freighter.":
            "Mit mehreren Kauf-Hubs noch nicht verf\u00fcgbar \u2013 jeder Hub hat seinen eigenen letzten Frachter.",
        "The plan is not calculated yet \u2013 wait a moment and try again.":
            "Der Plan ist noch nicht gerechnet \u2013 kurz warten und noch einmal versuchen.",
        "The shopping list is empty \u2013 there is nothing to haul.":
            "Die Einkaufsliste ist leer \u2013 es gibt nichts zu fahren.",
        "The last freighter is already {pct} % full \u2013 nothing to add.":
            "Der letzte Frachter ist schon zu {pct} % voll \u2013 nichts hinzuzuf\u00fcgen.",
        "No end product with a sale price and a profit \u2013 nothing is raised.":
            "Kein Endprodukt mit Verkaufspreis und Gewinn \u2013 nichts wird erh\u00f6ht.",
        "More of the profitable end products adds no freight volume (your stock covers it) \u2013 nothing is raised.":
            "Mehr von den profitablen Endprodukten bringt kein Frachtvolumen (dein Bestand deckt es) \u2013 nichts wird erh\u00f6ht.",
        "The free space in the last freighter ({v} m\u00b3) is smaller than one more blueprint copy of any profitable end product.":
            "Der freie Platz im letzten Frachter ({v} m\u00b3) ist kleiner als eine weitere Blaupausen-Kopie eines profitablen Endprodukts.",
        "The plan could not be calculated for other quantities \u2013 nothing was changed.":
            "Der Plan lie\u00df sich f\u00fcr andere Mengen nicht rechnen \u2013 nichts wurde ge\u00e4ndert.",
        "Freighter {n} of {n}: {a} % \u2192 {b} % full":
            "Frachter {n} von {n}: {a} % \u2192 {b} % voll",
        "Shopping list volume: {a} \u2192 {b} m\u00b3 ({cap} m\u00b3 per trip)":
            "Volumen der Einkaufsliste: {a} \u2192 {b} m\u00b3 ({cap} m\u00b3 je Fahrt)",
        "Not raised (no profit or no sale price): {liste}":
            "Nicht erh\u00f6ht (kein Gewinn oder kein Verkaufspreis): {liste}",
        "Not raised (more of it adds no freight volume): {liste}":
            "Nicht erh\u00f6ht (mehr davon bringt kein Frachtvolumen): {liste}",
        "Quantities grow in whole blueprint copies. Nothing changes until you apply.":
            "Die Mengen wachsen in ganzen Blaupausen-Kopien. Ge\u00e4ndert wird erst mit \u00dcbernehmen.",
        "Now":
            "Jetzt",
        "New":
            "Neu",
        "One copy":
            "Eine Kopie",
        "Apply quantities":
            "Mengen \u00fcbernehmen",
        "Freighter filled: {n} quantity(ies) raised, last trip {b} % full.":
            "Frachter gef\u00fcllt: {n} Menge(n) erh\u00f6ht, letzte Fahrt zu {b} % voll.",
        "After recalculating, the plan needs {ist} trip(s) instead of {soll} \u2013 the forecast was off. Lower one quantity.":
            "Nach dem Neurechnen braucht der Plan {ist} Fahrt(en) statt {soll} \u2013 die Vorschau lag daneben. Eine Menge senken.",
        # ---- Skills for this build plan: nur mit Rolle (emm1380) ----
        "{n} character(s) without a role in \u201eBuild characters\u201c are not listed.":
            '{n} Charakter(e) ohne Rolle in „Bau-Charaktere“ stehen nicht in der Liste.',
        # ---- Bauzeit: was braechte eine Blaupause mehr (emm1378) ----
        "Blueprint / formula":
            "Blaupause / Formel",
        "How many of this blueprint or formula the run planner counts with.":
            "Mit wie vielen dieser Blaupause oder Formel der Run planner rechnet.",
        "{pct} % chance":
            "{pct} % Chance",
        "T2 copies in \u2248{d}":
            "T2-Kopien in \u2248{d}",
        "What comes out \u00b7 decryptor \u00b7 time until the T2 copies are ready (copying + invention as set below). Second line: attempts, success chance, invention cost.":
            "Was herauskommt \u00b7 Decryptor \u00b7 Zeit, bis die T2-Kopien fertig sind (Kopieren + Invention wie unten eingestellt). Zweite Zeile: Versuche, Erfolgschance, Invention-Kosten.",
        "That is this bar":
            "Das ist diese Leiste",
        "The industry bar":
            "Die Industrie-Leiste",
        "The tools bar":
            "Die Werkzeug-Leiste",
        "Everything for building. One sentence per entry \u2013 this help does not switch pages.":
            "Alles zum Bauen. Ein Satz je Eintrag \u2013 diese Hilfe wechselt keine Seite.",
        "Trading and account pages. One sentence per entry \u2013 this help does not switch pages.":
            "Handel und Konto. Ein Satz je Eintrag \u2013 diese Hilfe wechselt keine Seite.",
        "Starts a build plan for an item you choose \u2013 search it by name.":
            "Startet einen Bauplan f\u00fcr ein Item deiner Wahl \u2013 such es \u00fcber den Namen.",
        "Your saved build plans with progress and profit. Open one to go on building.":
            "Deine gespeicherten Baupl\u00e4ne mit Fortschritt und Gewinn. \u00d6ffne einen, um weiterzubauen.",
        "What your characters own and where it lies.":
            "Was deine Charaktere besitzen und wo es liegt.",
        "Your regions ranked by ISK traded in 90 days, with the top items of each place.":
            "Deine Regionen nach gehandelten ISK in 90 Tagen, mit den Top-Items je Ort.",
        "Explains every entry of this bar in one sentence.":
            "Erkl\u00e4rt jeden Eintrag dieser Leiste in einem Satz.",
        "Close all invention cards":
            "Alle Invention-Karten zuklappen",
        "Open all invention cards":
            "Alle Invention-Karten aufklappen",
        "Faster stages save at most {x}: copying + invention take {s} as set now, and the end products wait for them.":
            "Schnellere Stufen sparen h\u00f6chstens {x}: Kopieren + Invention dauern, wie jetzt eingestellt, {s}, und die Endprodukte warten darauf.",
        "Even unlimited blueprints would not make this plan faster \u2013 copying + invention, as set now, are the limit.":
            "Auch unbegrenzt viele Blaupausen w\u00fcrden diesen Plan nicht schneller machen \u2013 Kopieren + Invention, wie jetzt eingestellt, begrenzen.",
        "Wallet, transactions and prices are being fetched from ESI.":
            "Wallet, Transaktionen und Preise kommen gerade von ESI.",
        "Nothing to show":
            "Nichts anzuzeigen",
        "No favourites yet":
            "Noch keine Favoriten",
        "Right-click an item and choose „Add to favourites“.":
            "Rechtsklick auf ein Item und „Zu Favoriten hinzufügen“ wählen.",
        "Shopping list not calculated yet":
            "Einkaufsliste noch nicht berechnet",
        "Nothing to buy for this selection":
            "Für diese Auswahl gibt es nichts zu kaufen",
        "Choose another list under „Shopping for“.":
            "Oben bei „Einkaufen für“ eine andere Liste wählen.",
        "Your shopping list is empty":
            "Dein Einkaufswagen ist leer",
        "Right-click an item and choose „→ Shopping list“, or add it on the right.":
            "Rechtsklick auf ein Item und „→ Einkaufswagen“ wählen, oder rechts hinzufügen.",
        "The sell list is filled from it.":
            "Daraus füllt sich die Verkaufsliste.",
        "The list is cleared":
            "Die Liste ist geleert",
        "„Fill from portfolio“ brings it back.":
            "„Aus Portfolio füllen“ holt sie zurück.",
        "All items are hidden":
            "Alle Items sind ausgeblendet",
        "They have a buy order and „Hide active orders“ is on.":
            "Sie haben eine Buy-Order und „Aktive Orders ausblenden“ ist an.",
        "Nothing to sell for this selection":
            "Für diese Auswahl gibt es nichts zu verkaufen",
        "Choose another list under „Selling for“.":
            "Oben bei „Verkaufen für“ eine andere Liste wählen.",
        "The sell list is filled from your portfolio.":
            "Die Verkaufsliste füllt sich aus deinem Portfolio.",
        "Nothing to sell at this hub":
            "An diesem Hub gibt es nichts zu verkaufen",
        "Only items with a known purchase price are listed.":
            "Hier stehen nur Items mit bekanntem Einkaufspreis.",
        "No prices for this hub yet":
            "Noch keine Preise für diesen Hub",
        "Press „Load prices“ at the top.":
            "Oben auf „Preise laden“ drücken.",
        "Nothing is ready to sell at this hub":
            "An diesem Hub ist noch nichts verkaufsbereit",
        "Items appear here once they reach your target margin.":
            "Items erscheinen hier, sobald sie deine Ziel-Marge erreichen.",
        "Nothing matches the character, period and selection chosen at the top.":
            "Nichts passt zu Charakter, Zeitraum und Auswahl oben.",
        "Shopping list of this build plan":
            "Einkaufsliste dieses Bauplans",
        "Explains the hub: what it controls and how to add or remove one.":
            "Erkl\u00e4rt den Hub: was er steuert und wie man einen hinzuf\u00fcgt oder entfernt.",
        "The global hub":
            "Der globale Hub",
        "The market Eve MoMa works with. Prices, margins and deals on almost every page come from this one place.":
            "Der Markt, mit dem Eve MoMa arbeitet. Preise, Margen und Deals auf fast jeder Seite kommen von diesem einen Ort.",
        "Where it applies":
            "Wo er gilt",
        'Daytrade, Swing, Portfolio, Sell list, Order update, Shopping list and Industry use it. Regional Trading, Firesales and Doctrines have their own.':
            'Daytrade, Swing, Portfolio, Sell list, Order update, Shopping list und Industry nutzen ihn. Regional Trading, Firesales und Doctrines haben eigene.',
        "After switching":
            "Nach dem Wechsel",
        "Run \u201eMarket scan\u201c again after you switch \u2013 until then the pages still show the prices of the old hub.":
            'Starte nach dem Wechsel „Markt-Scan“ erneut – bis dahin zeigen die Seiten noch die Preise des alten Hubs.',
        "Add a hub":
            "Hub hinzuf\u00fcgen",
        "The \u201e+\u201c adds a player structure or any NPC station: dock there, right-click its name, \u201eCopy Info\u201c, paste it here.":
            "Das \u201e+\u201c f\u00fcgt eine Spieler-Struktur oder eine beliebige NPC-Station hinzu: dort andocken, Rechtsklick auf den Namen, \u201eCopy Info\u201c, hier einf\u00fcgen.",
        "What a structure needs":
            "Was eine Struktur braucht",
        "A linked character with docking and market access there. Link characters under \u201eCharacters\u201c.":
            'Einen verlinkten Charakter mit Andock- und Marktzugang dort. Charaktere verlinkst du unter „Charaktere“.',
        "Remove a hub":
            "Hub entfernen",
        "Select it, right-click the hub box and choose \u201eRemove \u2026 from the list\u201c. The five big NPC hubs cannot be removed.":
            "W\u00e4hle ihn aus, Rechtsklick auf das Hub-Feld und \u201e\u2026 aus der Liste entfernen\u201c. Die f\u00fcnf gro\u00dfen NPC-Hubs lassen sich nicht entfernen.",
        "That is the hub":
            "Das ist der Hub",
        "Even unlimited blueprints would not make this plan faster \u2013 job slots are the limit.":
            "Auch unbegrenzt viele Blaupausen w\u00fcrden diesen Plan nicht schneller machen \u2013 die Job-Slots sind die Grenze.",
        "Note: this check calculates {a} for the plan as it is, the card shows {b} \u2013 treat the savings as rough.":
            "Hinweis: diese Pr\u00fcfung rechnet f\u00fcr den Plan, wie er ist, {a}, die Karte zeigt {b} \u2013 nimm die Ersparnis als grobe Angabe.",
        # ---- Fill up freighter: Mindest-Marge (emm1386) ----
        "Held back by the minimum margin of {pct} %: {liste}. Lower the minimum margin in the Fill up freighter window to let them grow.":
            'Von der Mindest-Marge von {pct} % zurückgehalten: {liste}. Senke die Mindest-Marge im Fenster „Frachter auffüllen“, damit sie wachsen dürfen.',
        "Raises the end products until the last freighter is full.\nEnd products below the minimum margin keep their quantity (0 = off).":
            "Erh\u00f6ht die Endprodukte, bis der letzte Frachter voll ist.\nEndprodukte unter der Mindest-Marge behalten ihre Menge (0 = aus).",
        "Your buy order price: one tick above the best buy order. Click copies it. The total adds the broker fee. Buying the whole quantity instantly from the sell orders would cost \u00d8 {sofort} each.":
            "Dein Kauf-Order-Preis: ein Tick \u00fcber der besten Kauf-Order. Klick kopiert ihn. Die Summe rechnet die Broker-Geb\u00fchr dazu. Die ganze Menge sofort aus den Sell-Orders zu kaufen w\u00fcrde \u00d8 {sofort} je St\u00fcck kosten.",
        "Average price when you buy the whole quantity right now from the sell orders.":
            "Durchschnittspreis, wenn du die ganze Menge jetzt sofort aus den Sell-Orders kaufst.",
        "Buy via your own buy order (order price + broker), sell via sell order (after tax + broker on the selling side).":
            "Kauf \u00fcber die eigene Kauf-Order (Order-Preis + Broker), Verkauf per Sell-Order (nach Steuer + Broker auf der Verkaufsseite).",
        "Profit in ISK: buy via your own buy order (order price + broker), sell via your own sell order (tax + broker on the selling side).":
            "Gewinn in ISK: Kauf \u00fcber die eigene Kauf-Order (Order-Preis + Broker), Verkauf per eigener Sell-Order (Steuer + Broker auf der Verkaufsseite).",
        "Buy-order rows: your order price \u00d7 quantity + broker fee. Instant rows: real order depth of the chosen hub.":
            "Kauf-Order-Zeilen: dein Order-Preis \u00d7 Menge + Broker-Geb\u00fchr. Sofortkauf-Zeilen: echte Order-Tiefe des gew\u00e4hlten Hubs.",
        "Minimum margin:":
            "Mindest-Marge:",
        "Not raised (margin below {pct} %): {liste}":
            "Nicht erh\u00f6ht (Marge unter {pct} %): {liste}",
        "Every end product with a profit is below the minimum margin of {pct} % \u2013 nothing is raised.":
            "Jedes Endprodukt mit Gewinn liegt unter der Mindest-Marge von {pct} % \u2013 nichts wird erh\u00f6ht.",
        # ---- My blueprints: Verplante ausblenden (emm1377) ----
        "Hide planned":
            "Ohne Geplante",
        "Hides every blueprint whose product one of your open build plans already builds \u2013 frozen or not. Completed and archived plans do not count. The whole row disappears, even if the plan needs only some of your copies.":
            "Blendet jede Blaupause aus, deren Produkt einer deiner offenen Baupl\u00e4ne schon baut \u2013 eingefroren oder nicht. Abgeschlossene und archivierte Pl\u00e4ne z\u00e4hlen nicht. Die ganze Zeile verschwindet, auch wenn der Plan nur einen Teil deiner Kopien braucht.",
        # ---- My blueprints: nur an meinen Baustrukturen (emm1660) ----
        "My structures":
            "Baustrukturen",
        "Only blueprints that are at one of your linked build structures or in a job there, also inside containers. If only some of your copies are there, the whole row stays and the number counts all of them. Blueprints with an unknown place (corp hangar) stay visible.":
            "Nur Blaupausen, die an einer deiner verkn\u00fcpften Baustrukturen liegen oder dort in einem Job stecken, auch in Containern. Liegt nur ein Teil deiner Kopien dort, bleibt die ganze Zeile stehen und die Anzahl z\u00e4hlt alle. Blaupausen mit unbekanntem Ort (Corp-Hangar) bleiben sichtbar.",
        "{k} hidden (not at your build structures)":
            "{k} ausgeblendet (nicht an deinen Baustrukturen)",
        "{k} with an unknown place":
            "{k} mit unbekanntem Ort",
        "no build structure linked - all shown":
            "keine Baustruktur verkn\u00fcpft - alle gezeigt",
        "looking up where they are \u2026":
            "sehe nach, wo sie liegen \u2026",
        "{k} hidden (in build plans)":
            "{k} ausgeblendet (in Baupl\u00e4nen)",
        # ---- Bauzeit: woraus sie besteht (emm1375) ----
        "Waiting for copying + invention":
            "Warten auf Copying + Invention",
        "Reactions 1":
            "Reaktionen 1",
        "Reactions 2":
            "Reaktionen 2",
        "Duration":
            "Dauer",
        "Share":
            "Anteil",
        "Longest job":
            "L\u00e4ngster Job",
        "On top: {w} waiting for copying + invention before the end products can start.":
            "Dazu kommen {w} Warten auf Copying + Invention, bevor die Endprodukte starten k\u00f6nnen.",
        "Longest stage: {stufe} ({dauer}) \u2013 set by {name} on {char}.":
            "L\u00e4ngste Stufe: {stufe} ({dauer}) \u2013 bestimmt von {name} auf {char}.",
        "Click for the breakdown.":
            "Klick zeigt die Aufteilung.",
        "No build time calculated yet \u2013 open the Run planner once.":
            "Noch keine Bauzeit gerechnet \u2013 den Run planner einmal \u00f6ffnen.",
        # ---- My skills: Knopf zum Plan (emm1374) ----
        "Show needed skills for this build plan":
            "N\u00f6tige Skills f\u00fcr diesen Bauplan zeigen",
        "Opens the list of skills this build plan needs at minimum, with every character next to it \u2013 red where a character still has to train. The same window as Tools \u2192 Skills.":
            "\u00d6ffnet die Liste der Skills, die dieser Bauplan mindestens braucht, mit jedem Charakter daneben \u2013 rot, wo ein Charakter noch lernen muss. Dasselbe Fenster wie Tools \u2192 Skills.",
        # ---- Portfolio: eine Zeile je Ort und Art (emm1373) ----
        "Show items in market":
            "Items am Markt zeigen",
        "On: items standing in your own sell orders are listed too. Off: only what is in your hangar. The cockpit always counts everything.":
            "An: Items, die in deinen eigenen Sell-Orders stehen, werden mitgelistet. Aus: nur was im Hangar liegt. Das Cockpit z\u00e4hlt immer alles.",
        "When does an item get SELL?":
            "Wann bekommt ein Item SELL?",
        "When its net margin (after tax and broker) reaches your target margin. Set it in <a href=\"settings:s_margin\">Settings</a> \u2013 click the word.":
            "Sobald seine Netto-Marge (nach Steuer und Broker) deine Ziel-Marge erreicht. Einstellbar in den <a href=\"settings:s_margin\">Settings</a> \u2013 Wort anklicken.",
        "The third tab: your open orders whose time on the market ends soon, with the new price and whether adjusting is worth it.":
            "Der dritte Reiter: deine offenen Orders, deren Laufzeit bald endet, mit dem neuen Preis und ob sich das Anpassen lohnt.",
        "\u201eOnly at hub\u201c: only what is at the hub chosen at the top. \u201eShow items in market\u201c: also what stands in your sell orders.":
            '„Nur am Hub“: nur was am oben gewählten Hub liegt. „Items am Markt zeigen“: auch was in deinen Sell-Orders steht.',
        "Orders running out":
            "Auslaufende Orders",
        "Two switches":
            "Zwei Schalter",
        "Build cost per unit from your build plan(s) \u2013 for items you built yourself. Bought items have their price under \u201e\u00d8 buy\u201c.":
            "Baukosten je St\u00fcck aus deinen Baupl\u00e4nen \u2013 f\u00fcr selbst gebaute Items. Gekaufte haben ihren Preis unter \u201e\u00d8-Kauf\u201c.",
        "The price the margin next to it is calculated with: the price of your own sell order, otherwise the cheapest sell order at the hub.":
            "Der Preis, mit dem die Marge daneben gerechnet ist: der deiner eigenen Sell-Order, sonst die g\u00fcnstigste Sell-Order am Hub.",
        "The price of YOUR sell order.":
            "Der Preis DEINER Sell-Order.",
        "The cheapest sell order at the hub at the last market scan.":
            "Die g\u00fcnstigste Sell-Order am Hub beim letzten Markt-Scan.",
        "Built, not bought \u2013 the cost is in the column \u201eBuild\u201c.":
            "Gebaut, nicht gekauft \u2013 die Kosten stehen in der Spalte \u201eBau\u201c.",
        "The margin uses the average of both: {preis}.":
            "Die Marge rechnet mit dem Schnitt aus beidem: {preis}.",
        "Selling for:":
            "Verkaufen f\u00fcr:",
        "Selling for":
            "Verkaufen f\u00fcr",
        "Orders for:":
            "Orders f\u00fcr:",
        "Orders for":
            "Orders f\u00fcr",
        "(archived)":
            "(archiviert)",
        "Choose what this list shows: your standard trading list (what is ready to sell) and/or the end products of your build plans. Every end product is listed with its build cost, the price at this hub and your profit.":
            "W\u00e4hle, was diese Liste zeigt: deine Standard-Handelsliste (was verkaufsbereit ist) und/oder die Endprodukte deiner Baupl\u00e4ne. Jedes Endprodukt steht mit Baukosten, Preis an diesem Hub und deinem Gewinn da.",
        "Price for {pct} %":
            "Preis f\u00fcr {pct} %",
        "The price that earns your target margin from the settings. Click a price to copy it.":
            "Der Preis, der deine Ziel-Marge aus den Einstellungen bringt. Ein Klick auf den Preis kopiert ihn.",
        "{n} built item(s) are ready to sell here \u2013 choose the build plan under \u201eSelling for\u201c.":
            "{n} gebaute Items sind hier verkaufsbereit \u2013 w\u00e4hle oben unter \u201eVerkaufen f\u00fcr\u201c den Bauplan.",
        "Only items you built are ready here":
            "Hier ist nur Gebautes verkaufsbereit",
        "Choose the build plan under \u201eSelling for\u201c.":
            "W\u00e4hle den Bauplan unter \u201eVerkaufen f\u00fcr\u201c.",
        "{n} of {m} end products do not lie at this hub.":
            "{n} von {m} Endprodukten liegen nicht an diesem Hub.",
        "None of it lies at the hub chosen at the top \u2013 the build plan makes {n}.":
            "Am oben gew\u00e4hlten Hub liegt nichts davon \u2013 der Bauplan baut {n}.",
        "Your average purchase price per unit.":
            "Dein durchschnittlicher Einkaufspreis je St\u00fcck.",
        "Build cost per unit \u2013 all costs of the build plan.":
            "Baukosten je St\u00fcck \u2013 alle Kosten des Bauplans.",
        "Your profit in percent of the cost if you sell at the price on the left \u2013 after sales tax and broker fee: {isk} per unit.":
            "Dein Gewinn in Prozent der Kosten, wenn du zum Preis links verkaufst \u2013 nach Sales Tax und Broker Fee: {isk} je St\u00fcck.",
        "Click copies this price. It earns exactly your target margin of {pct} % after all fees \u2013 use it when the market price would be too low.":
            "Ein Klick kopiert diesen Preis. Er bringt genau deine Ziel-Marge von {pct} % nach allen Geb\u00fchren \u2013 nimm ihn, wenn der Marktpreis zu niedrig w\u00e4re.",
        "End product of the build plan chosen at the top: {n} unit(s) at {cost} build cost per unit (all costs of the plan).":
            "Endprodukt des oben gew\u00e4hlten Bauplans: {n} St\u00fcck zu {cost} Baukosten je St\u00fcck (alle Kosten des Plans).",
        "Which orders this page shows: your trade orders and/or the orders of your build plans. A buy order gets its build plan when you place it with \u201eBuy order\u201c in the shopping list, or by right-click \u2192 \u201eBelongs to build plan\u201c. A sell order belongs to a build plan when it sells what the plan built.":
            "Welche Orders diese Seite zeigt: deine Handels-Orders und/oder die Orders deiner Baupl\u00e4ne. Eine Kauf-Order bekommt ihren Bauplan, wenn du sie mit \u201eBuy-Order\u201c in der Shopping list aufgibst, oder per Rechtsklick \u2192 \u201eGeh\u00f6rt zu Bauplan\u201c. Eine Verkaufs-Order geh\u00f6rt zu einem Bauplan, wenn sie verkauft, was er gebaut hat.",
        "Only trade orders":
            "Nur Handels-Orders",
        "Trade orders":
            "Handels-Orders",
        "{n} more order(s) hidden, {k} of them to adjust \u2013 choose \u201eAll orders\u201c to see them.":
            "{n} weitere Order(s) versteckt, {k} davon anzupassen \u2013 w\u00e4hle \u201eAlle Orders\u201c, um sie zu sehen.",
        "Tick your trading list and/or build plans. A plan lists its end products with build cost, hub price, profit and the price for your target margin.":
            "Hake Handelsliste und/oder Baupl\u00e4ne an. Ein Plan zeigt seine Endprodukte mit Baukosten, Hub-Preis, Gewinn und dem Preis f\u00fcr die Ziel-Marge.",
        "Starts with your trade orders only. Tick build plans to see their orders too \u2013 the cockpit says how many are hidden.":
            "Beginnt nur mit deinen Handels-Orders. Hake Baupl\u00e4ne an, um auch ihre Orders zu sehen \u2013 das Cockpit sagt, wie viele versteckt sind.",
        "Build plan:":
            "Bauplan:",
        "Profit from:":
            "Gewinn aus:",
        "Items from:":
            "Items aus:",
        "Items from":
            "Items aus",
        "All sales":
            "Alle Verk\u00e4ufe",
        "Only trades":
            "Nur Handel",
        "Only build plans":
            "Nur Baupl\u00e4ne",
        "{name} ({n} sold)":
            "{name} ({n} verkauft)",
        "All items":
            "Alle Items",
        "Only trade items":
            "Nur Handelsware",
        "Only build plan items":
            "Nur Bauplan-Items",
        "Trade items":
            "Handelsware",
        "Which sales this page counts: your trades (bought and sold again) and/or what your build plans built. A sale that is partly bought and partly built is split. The numbers in the cockpit follow this choice.":
            "Welche Verk\u00e4ufe diese Seite z\u00e4hlt: deinen Handel (gekauft und wieder verkauft) und/oder was deine Baupl\u00e4ne gebaut haben. Ein Verkauf, der teils gekauft und teils gebaut ist, wird aufgeteilt. Die Zahlen im Cockpit folgen dieser Auswahl.",
        "Which items the table lists: trade items (everything that does not come from a build plan) and/or the items your build plans built. The cockpit always counts everything.":
            "Welche Items die Tabelle zeigt: Handelsware (alles, was nicht aus einem Bauplan kommt) und/oder die Items, die deine Baupl\u00e4ne gebaut haben. Das Cockpit z\u00e4hlt immer alles.",
        "List everything, only trade items, or only what one of your build plans built.":
            "Alles zeigen, nur Handelsware oder nur, was einer deiner Baupl\u00e4ne gebaut hat.",
        "The bought units of this item at their purchase price. The built units have their own row.":
            "Die gekauften St\u00fcck dieses Items zu ihrem Einkaufspreis. Die gebauten St\u00fcck haben ihre eigene Zeile.",
        "\u00d8 sell":
            "\u00d8-Verkauf",
        "What you paid per unit on average - for the sold units you bought.":
            "Was du im Schnitt je St\u00fcck bezahlt hast - f\u00fcr die verkauften St\u00fcck, die du gekauft hast.",
        "Build cost per unit - for the sold units that came from a build plan.":
            "Baukosten je St\u00fcck - f\u00fcr die verkauften St\u00fcck, die aus einem Bauplan kamen.",
        "Your average sale price per unit, before sales tax and broker fee.":
            "Dein durchschnittlicher Verkaufspreis je St\u00fcck, vor Sales Tax und Broker Fee.",
        "Your real profit from finished sales: what you sold, minus what it cost, sales tax and broker fees.":
            "Dein echter Gewinn aus abgeschlossenen Verk\u00e4ufen: was du verkauft hast, minus Kosten, Sales Tax und Broker Fees.",
        "Profit from":
            "Gewinn aus",
        "Count all sales, only trades, or only what one or more of your build plans built.":
            "Alle Verk\u00e4ufe z\u00e4hlen, nur Handel oder nur, was einer oder mehrere deiner Baupl\u00e4ne gebaut haben.",
        "Period":
            "Zeitraum",
        "How far back sales count. \u201eAll\u201c is the safest: a short period can cut off the purchases that belong to a sale.":
            "Wie weit zur\u00fcck Verk\u00e4ufe z\u00e4hlen. \u201eAll\u201c ist am sichersten: ein kurzer Zeitraum kann die K\u00e4ufe abschneiden, die zu einem Verkauf geh\u00f6ren.",
        "What counts":
            "Was zählt",
        "A sale only counts when MoMa knows what the item cost: a market buy or a build plan. Items from contracts, PI or loot are left out.":
            "Ein Verkauf zählt nur, wenn MoMa weiß, was das Item gekostet hat: Marktkauf oder Bauplan. Items aus Verträgen, PI oder Loot fallen weg.",
        "{n} sold units not counted: no purchase known":
            "{n} verkaufte Stück nicht gezählt: kein Einkauf bekannt",
        "Profits only counts a sale when MoMa knows what the item cost: a market purchase by one of your trading characters, a build plan, or your own price (right-click the item in the Portfolio). Items from contracts, planetary industry or loot have no cost, so their sale is left out. Most units:":
            "Profits zählt einen Verkauf nur, wenn MoMa weiß, was das Item gekostet hat: ein Marktkauf eines deiner verknüpften Charaktere, ein Bauplan oder dein eigener Preis (Rechtsklick auf das Item im Portfolio). Items aus Verträgen, Planetary Industry oder Loot haben keine Kosten, ihr Verkauf fällt deshalb weg. Die meisten Stück:",
        "The ring shows where your revenue went. Drag to turn the rings, or click a small one: profit since your last start, 7 and 30 days.":
            "Der Ring zeigt, wohin dein Umsatz ging. Ziehen dreht die Ringe, ein Klick holt einen nach vorn: seit letztem Start, 7 und 30 Tage.",
        "One row per item: its cost, your average sale price and the profit. Hammer = built. Right-click shows the single buys and sales.":
            "Eine Zeile je Item: Kosten, dein mittlerer Verkaufspreis und der Gewinn. Hammer = gebaut. Rechtsklick zeigt die einzelnen K\u00e4ufe und Verk\u00e4ufe.",
        "Nothing from this selection is here.":
            "Von dieser Auswahl liegt hier nichts.",
        "For everything: choose \u201eAll characters\u201c at the top.":
            "F\u00fcr alles: oben \u201eAlle Charaktere\u201c w\u00e4hlen.",
        "{name} has nothing at {hub}":
            "{name} hat nichts an {hub}",
        "Nothing to show at {hub}":
            "Nichts zu zeigen an {hub}",
        "In hangars at other places: {n} items":
            "In Hangars an anderen Orten: {n} Items",
        "In your sell orders: {n} items":
            "In deinen Sell-Orders: {n} Items",
        "Show all places":
            "Alle Orte zeigen",
        "Show transactions":
            "Transaktionen anzeigen",
        "Shopping for:":
            "Einkaufen f\u00fcr:",
        "Standard trading list":
            "Standard-Handelsliste",
        "Choose which list you see: your standard trading list or the shopping list of one frozen build plan.":
            "W\u00e4hle, welche Liste du siehst: deine Standard-Handelsliste oder die Einkaufsliste eines eingefrorenen Bauplans.",
        "Plan items: place buy orders":
            "Plan-Material: Kauf-Orders stellen",
        "Plan items: buy from sell orders":
            "Plan-Material: aus Sell-Orders kaufen",
        "How the materials of the chosen build plans are bought. Buy orders: \u201eBuy order\u201c copies your order price, the total counts that price plus broker. Sell orders: the rows go into \u201eCopy multibuy\u201c. One row can differ \u2013 right-click it.":
            'Wie das Material der gewählten Baupläne gekauft wird. Kauf-Orders: „Buy-Order“ kopiert deinen Order-Preis, die Summe rechnet diesen Preis plus Broker. Sell-Orders: die Zeilen gehen in „Multibuy kopieren“. Eine einzelne Zeile kann abweichen – per Rechtsklick.',
        "build plan":
            "Bauplan",
        "(ordered \u2013 waiting)":
            "(bestellt \u2013 wartet)",
        "(copied \u2013 waiting for EVE)":
            "(kopiert \u2013 wartet auf EVE)",
        "(price copied \u2013 waiting for EVE)":
            "(Preis kopiert \u2013 wartet auf EVE)",
        "EVE did not send the stock of {namen} \u2013 this list may be too long.":
            "EVE hat den Bestand von {namen} nicht geschickt \u2013 diese Liste ist vielleicht zu lang.",
        "{n} job(s) belong to no build plan yet \u2013 this list may be too long. Open {namen}, Run planner, and assign them.":
            "{n} Job(s) gehören noch zu keinem Bauplan \u2013 diese Liste ist vielleicht zu lang. {namen} öffnen, im Run planner zuordnen.",
        "{n} job(s) fit more than one build plan \u2013 this list may be too long. Click \u201eWhich build plan?\u201c on the right.":
            "{n} Job(s) passen zu mehreren Bauplänen \u2013 diese Liste ist vielleicht zu lang. Rechts \u201eWelcher Bauplan?\u201c klicken.",
        "{n} job(s) fit more than one of these build plans \u2013 their material is already taken off.":
            "{n} Job(s) passen zu mehreren dieser Baupläne \u2013 ihr Material ist schon abgezogen.",
        "Which build plan? ({n})":
            "Welcher Bauplan? ({n})",
        "These jobs fit more than one build plan. Until you choose, their material stays on this list. You are asked only once.":
            "Diese Jobs passen zu mehreren Bauplänen. Bis du wählst, bleibt ihr Material auf dieser Liste. Du wirst nur einmal gefragt.",
        "The chosen build plans are missing nothing.":
            "Den gew\u00e4hlten Baupl\u00e4nen fehlt nichts.",
        "{n} lists together":
            "{n} Listen zusammen",
        "(Multi-Hub)":
            "(Multi-Hub)",
        "Multi-Hub is on for this build plan, but the shopping list only knows one hub. Open the plan and copy the list in its own shopping list window \u2013 or switch Multi-Hub off.":
            "Bei diesem Bauplan ist Multi-Hub an, die Shopping List kennt aber nur einen Hub. \u00d6ffne den Plan und kopiere die Liste in seinem eigenen Einkaufsfenster \u2013 oder schalte Multi-Hub aus.",
        "(not frozen)":
            "(nicht eingefroren)",
        "Freeze this build plan first \u2013 only a frozen plan keeps the same materials.":
            "Friere diesen Bauplan zuerst ein \u2013 nur ein eingefrorener Plan beh\u00e4lt dieselben Materialien.",
        "Only this build plan":
            "Nur dieser Bauplan",
        "Only the standard trading list":
            "Nur die Standard-Handelsliste",
        "Go to Shopping List":
            "Zur Einkaufsliste",
        "Save and freeze this plan first \u2013 the shopping list only lists frozen build plans.":
            "Speichere und friere diesen Plan zuerst ein \u2013 die Einkaufsliste f\u00fchrt nur eingefrorene Baupl\u00e4ne.",
        "Opens the shopping list in the left sidebar with this build plan chosen. The list works out what the plan is still missing by itself \u2013 buy there with buy orders or from sell orders. The plan must be saved and frozen.":
            "\u00d6ffnet die Einkaufsliste in der linken Leiste mit diesem Bauplan gew\u00e4hlt. Die Liste ermittelt selbst, was dem Plan noch fehlt \u2013 dort kaufst du per Kauf-Order oder aus Sell-Orders. Der Plan muss gespeichert und eingefroren sein.",
        "This row comes from a build plan \u2013 its quantity follows the plan.":
            "Diese Zeile kommt aus einem Bauplan \u2013 ihre Menge folgt dem Plan.",
        "Take {plan} off the shopping list? Your standard trading list stays as it is.":
            "{plan} von der Einkaufsliste nehmen? Deine Standard-Handelsliste bleibt, wie sie ist.",
        "Standard trading list not shown ({n} item(s)).":
            "Standard-Handelsliste nicht gezeigt ({n} Item(s)).",
        "Standard trading list: {a}  \u00b7  Build plans: {b}":
            "Standard-Handelsliste: {a}  \u00b7  Baupl\u00e4ne: {b}",
        "Shopping for":
            "Einkaufen f\u00fcr",
        "Choose your standard trading list or one frozen build plan. You always see one list. The switch sets buy orders or sell orders.":
            "W\u00e4hle deine Standard-Handelsliste oder einen eingefrorenen Bauplan. Du siehst immer eine Liste. Der Schalter stellt Kauf- oder Sell-Orders ein.",
        "(bought \u2013 the plan does not count it yet)":
            "(gekauft \u2013 der Plan z\u00e4hlt es noch nicht)",
        "Open build plan":
            "Bauplan \u00f6ffnen",
        "Opens the chosen build plan. You do not have to: while you are on this page, the list updates itself every 10 minutes.":
            "\u00d6ffnet den gew\u00e4hlten Bauplan. N\u00f6tig ist das nicht: solange du auf dieser Seite bist, erneuert sich die Liste alle 10 Minuten selbst.",
        "Still calculating for the switched locations \u2013 try again in a moment.":
            "Rechnet noch f\u00fcr die umgeschalteten Orte \u2013 gleich nochmal versuchen.",
        "Calculating the shopping list \u2026":
            "Einkaufsliste wird gerechnet \u2026",
        "Stock and jobs are being fetched from EVE \u2013 the list then appears by itself.":
            "Bestand und Jobs werden von EVE geholt \u2013 die Liste erscheint dann von selbst.",
        "Calculating the shopping list of {namen} \u2026":
            "Einkaufsliste von {namen} wird gerechnet \u2026",
        "Updating the build plan list \u2026":
            "Bauplan-Liste wird erneuert \u2026",
        "Self-check: {n} amount(s) differed from the open build plan \u2013 this list shows the build plan's numbers.":
            "Selbstkontrolle: {n} Menge(n) wichen vom ge\u00f6ffneten Bauplan ab \u2013 hier stehen die Zahlen des Bauplans.",
        "List is {m} min old and out of date \u2013 open {namen} once to update it.":
            "Liste ist {m} min alt und \u00fcberholt \u2013 \u00f6ffne {namen} einmal, dann ist sie wieder aktuell.",
        "Build plan list from {m} min ago":
            "Bauplan-Liste von vor {m} min",
        "Open {namen} once \u2013 then its shopping list appears here.":
            "\u00d6ffne {namen} einmal \u2013 dann erscheint seine Einkaufsliste hier.",
        "Bought":
            "Gekauft",
        "{n} on order":
            "{n} in Order",
        "on the way for {d} d":
            "seit {d} T unterwegs",
        "Open buy orders for material your frozen build plans still miss. Assign them to see which build plan each order belongs to.":
            "Offene Kauf-Orders f\u00fcr Material, das deinen eingefrorenen Baupl\u00e4nen noch fehlt. Ordne sie zu, dann siehst du, zu welchem Bauplan jede Order geh\u00f6rt.",
        "The build plan this buy order belongs to (set when you place it with \u201eBuy order\u201c in the shopping list, or by right-click).":
            "Der Bauplan, zu dem diese Kauf-Order geh\u00f6rt (gesetzt, wenn du sie mit \u201eBuy-Order\u201c in der Shopping list aufgibst, oder per Rechtsklick).",
        "All orders":
            "Alle Orders",
        "Only build plan orders":
            "Nur Bauplan-Orders",
        "Assign to build plans ({n})":
            "Baupl\u00e4nen zuordnen ({n})",
        "Belongs to build plan":
            "Geh\u00f6rt zu Bauplan",
        "No build plan":
            "Kein Bauplan",
        "Assign buy orders to build plans":
            "Kauf-Orders Baupl\u00e4nen zuordnen",
        "These open buy orders are for material your frozen build plans still miss. Assign them to the build plan? The shopping list keeps the full amount until the goods are at your build location.":
            "Diese offenen Kauf-Orders sind f\u00fcr Material, das deinen eingefrorenen Baupl\u00e4nen noch fehlt. Dem Bauplan zuordnen? Die Shopping list nennt die volle Menge, bis die Ware an deinem Bau-Ort liegt.",
        "{n} buy order(s) assigned.":
            "{n} Kauf-Order(s) zugeordnet.",
        "Bought so far / what the chosen build plans need. \u201eOn order\u201c: still open in a buy order you placed from this list.":
            "Bisher gekauft / was die gew\u00e4hlten Baupl\u00e4ne brauchen. \u201eIn Order\u201c: steht noch offen in einer Kauf-Order, die du aus dieser Liste gestellt hast.",
        "Only at hub":
            "Nur am Hub",
        "On: only what is at the hub chosen at the top \u2013 in your hangar there or in your sell orders there. Off: every place, one row per place. The cockpit always counts everything.":
            "An: nur, was am oben gew\u00e4hlten Hub liegt \u2013 dort im Hangar oder dort in deinen Sell-Orders. Aus: alle Orte, eine Zeile je Ort. Das Cockpit z\u00e4hlt immer alles.",
        # ---- Frachter: Deckel, Fuellstand, Kuerzen (emm1371) ----
        "Keep the cap at {pct} %: freighter {n} gets {b} % full":
            "Deckel bei {pct} % lassen: Frachter {n} wird zu {b} % voll",
        "Raise the cap to {pct} % of the daily volume: freighter {n} gets {b} % full":
            "Deckel auf {pct} % des Tagesvolumens anheben: Frachter {n} wird zu {b} % voll",
        "Every profitable end product is already at its cap ({pct} % of the daily trade volume) or has no trade history \u2013 nothing is raised.":
            "Jedes profitable Endprodukt steht schon an seinem Deckel ({pct} % des Tagesvolumens) oder hat keine Handelshistorie \u2013 nichts wird erh\u00f6ht.",
        "{a} \u2192 {b} freighter(s), the last one {p} % full":
            "{a} \u2192 {b} Frachter, der letzte zu {p} % voll",
        "Raise: fill up freighter {n}":
            "Erh\u00f6hen: Frachter {n} auff\u00fcllen",
        "Cut down: {n} full freighter(s) instead of {m}":
            "K\u00fcrzen: {n} volle Frachter statt {m}",
        "Build cost of the plan: {d} ISK":
            "Baukosten des Plans: {d} ISK",
        "At the cap of {pct} % of the daily trade volume: {liste}":
            "Am Deckel von {pct} % des Tagesvolumens: {liste}",
        "Not raised (no trade history): {liste}":
            "Nicht erh\u00f6ht (keine Handelshistorie): {liste}",
        "Quantities shrink in whole blueprint copies: loss-making end products first, then the one with the least profit per m\u00b3. Nothing changes until you apply.":
            "Die Mengen schrumpfen in ganzen Blaupausen-Kopien: zuerst Endprodukte mit Verlust, dann das mit dem wenigsten Gewinn je m\u00b3. Ge\u00e4ndert wird erst mit \u00dcbernehmen.",
        "Change":
            "\u00c4nderung",
        "Freighter cut: {n} quantity(ies) lowered, {f} trip(s), last one {b} % full.":
            "Frachter gek\u00fcrzt: {n} Menge(n) gesenkt, {f} Fahrt(en), die letzte zu {b} % voll.",
        "Last trip: {n} % full":
            "Letzte Fahrt: {n} % voll",
        "{n} trip(s), last one {p} % full":
            "{n} Fahrt(en), die letzte zu {p} % voll",
        # ---- Mengen-Vorschlag aus dem Handelsvolumen (emm987) ----
        "Suggested quantity \u2026":
            "Mengen-Vorschlag \u2026",
        "Asks for your share of the daily trade volume (e.g. 25 % \u2013 or 300 % to fill the market for three days) and sets the quantity of every end product accordingly, for the region of the sell hub. Buy and sell orders together: EVE does not report them separately.":
            "Fragt nach deinem Anteil am t\u00e4glichen Handelsvolumen (z. B. 25 % \u2013 oder 300 %, um den Markt f\u00fcr drei Tage zu f\u00fcllen) und setzt die Menge jedes Endprodukts entsprechend, f\u00fcr die Region des Verkaufs-Hubs. Kauf- und Verkaufsorder zusammen: EVE liefert sie nicht getrennt.",
        "Sell hub of this plan: {hub}\nBuild how much of the daily trade volume of its region? (%)\n25 = a quarter of one day \u00b7 100 = one day \u00b7 300 = three days":
            "Verkaufs-Hub dieses Plans: {hub}\nWie viel vom t\u00e4glichen Handelsvolumen seiner Region bauen? (%)\n25 =ein Viertel eines Tages \u00b7 100 = ein Tag \u00b7 300 = drei Tage",
        "The plan is frozen \u2013 its quantities are fixed.":
            "Der Plan ist eingefroren \u2013 seine Mengen stehen fest.",
        "The region of the sell hub \u201e{hub}\u201c is unknown \u2013 no trade volume.":
            "Die Region des Verkaufs-Hubs \u201e{hub}\u201c ist unbekannt \u2013 kein Handelsvolumen.",
        "{n} quantity(ies) set to {pct} % of the daily volume in the region of {hub} ({tage}-day average).":
            "{n} Menge(n) auf {pct} % des Tagesvolumens in der Region von {hub} gesetzt ({tage}-Tage-Schnitt).",
        "No trade history, unchanged: {liste}":
            "Keine Handelshistorie, unver\u00e4ndert: {liste}",
        "(the last scan is from {scan}, the hub above is {hub})":
            "(der letzte Scan stammt von {scan}, oben steht {hub})",
        "profit: prices were from another hub \u2013 recalculating \u2026":
            "Gewinn: Preise stammten von einem anderen Hub \u2013 wird neu gerechnet \u2026",
        "profit: loading My Blueprints \u2026":
            "Gewinn: My Blueprints laden \u2026",
        "profit: load recipes + run a market scan first":
            "Gewinn: erst SDE laden + einen Markt-Scan machen",
        "PLANETARY INDUSTRY": "PLANETARE INDUSTRIE",
        "no extractors": "keine Extraktoren",
        "Factories:": "Fabriken:",
        "Click to show or hide the stored items":
            "Klick zeigt oder versteckt die gelagerten Items",
        "storage: {m3} m\u00b3 \u00b7 {isk} ISK":
            "Lager: {m3} m\u00b3 \u00b7 {isk} ISK",
        "storage empty": "Lager leer",
        "{n} hidden": "{n} ausgeblendet",
        "Update PI": "PI aktualisieren",
        "Not loaded yet.": "Noch nicht geladen.",
        "Character switched": "Charakter gewechselt",
        "Character switched \u2013 press \u201eCheck orders\u201c to see the orders.":
            "Charakter gewechselt \u2013 dr\u00fccke \u201eOrders pr\u00fcfen\u201c, um die Orders zu sehen.",
        "EVE did not answer for {names} \u2013 the last known numbers stay, or are missing. Try again.":
            "EVE hat f\u00fcr {names} nicht geantwortet \u2013 die letzten bekannten Zahlen bleiben stehen oder fehlen. Versuch es noch einmal.",
        "Reading the system \u2026": "System wird gelesen \u2026",
        "EVE did not answer. Click Save again \u2013 Eve MoMa then reads the security later on its own.":
            "EVE hat nicht geantwortet. Klick noch einmal auf Speichern \u2013 Eve MoMa liest die Sicherheit dann sp\u00e4ter selbst nach.",
        "Highsec (\u00d71.0)":
            "Highsec (\u00d71.0)",
        "Lowsec (\u00d71.9)":
            "Lowsec (\u00d71.9)",
        "Null / wormhole (\u00d72.1)":
            "Null / Wurmloch (\u00d72.1)",
        "Type to filter, e.g. ship":
            "Tippen filtert, z. B. ship",
        "security not read yet":
            "Sicherheit noch nicht gelesen",
        "no system":
            "kein System",
        "not read yet \u2013 calculated as highsec until then":
            "noch nicht gelesen \u2013 bis dahin wie Highsec gerechnet",
        "Comes from the system above, EVE tells Eve MoMa. You cannot set it yourself.":
            "Kommt aus dem System oben, EVE nennt sie Eve MoMa. Selbst einstellen kannst du sie nicht.",
        "Until EVE has answered, the rig bonus is calculated as in highsec: too much time and material rather than too little.":
            "Bis EVE geantwortet hat, rechnet der Rig-Bonus wie im Highsec: eher zu viel Zeit und Material als zu wenig.",
        "Structure security corrected":
            "Sicherheit der Strukturen berichtigt",
        "These structures were saved with the wrong security:":
            "Diese Strukturen waren mit falscher Sicherheit gespeichert:",
        "Build time, material and job cost are now calculated with the right rig bonus. Open your build plans again. Frozen plans keep the old numbers until you unfreeze them.":
            "Bauzeit, Material und Jobkosten rechnen jetzt mit dem richtigen Rig-Bonus. \u00d6ffne deine Baupl\u00e4ne neu. Eingefrorene Pl\u00e4ne behalten die alten Zahlen, bis du sie auftaust.",
        "Shows what sits in the colony pins (storage, launchpad, command "
        "center) - i.e. what is waiting on the planet for pickup. "
        "POCO/Skyhook hangar contents are not provided by ESI. The ISK "
        "column uses CCP's server-wide average price, not a hub price.":
            "Zeigt, was in den Kolonie-Gebäuden liegt (Lager, "
            "Launchpad, Command Center) – also das, was auf dem "
            "Planeten zum Abholen bereitliegt. Inhalte im POCO-/"
            "Skyhook-Hangar gibt ESI nicht her. Die ISK-Spalte nutzt CCPs "
            "serverweiten Durchschnittspreis, keinen Hub-Preis.",
        "Switch on 'Planetary Industry (PI)' in Settings first, then "
        "re-link your character (Characters tab).":
            "Schalte zuerst in den Einstellungen „Planetare Industrie "
            "(PI)“ ein und verlinke deinen Charakter neu (Reiter "
            "Charaktere).",
        "Loading PI colonies ...": "Lade PI-Kolonien …",
        "PI update failed: {err}": "PI-Update fehlgeschlagen: {err}",
        "in {dur} ({at})": "in {dur} ({at})",
        "EXPIRED {dur} ago ({at})": "ABGELAUFEN seit {dur} ({at})",
        "{n}/h": "{n}/h",
        "{n} colonies, as of {at}": "{n} Kolonien, Stand {at}",
        "No PI colonies found.": "Keine PI-Kolonien gefunden.",
        "No PI permission: {who} - re-link the character "
        "(Characters tab).":
            "Keine PI-Berechtigung: {who} – Charakter neu verlinken "
            "(Reiter Charaktere).",
        "Errors: {what}": "Fehler: {what}",
        "On (PI timers and planet storage)":
            "An (PI-Timer und Planeten-Lager)",
        "Planetary Industry (PI)": "Planetare Industrie (PI)",
        "On: the PI tab shows your planet colonies - extractor timers, "
        "what the factories run, and what sits in storage (quantity, m3 "
        "and an ISK estimate). Needs the scope "
        "esi-planets.manage_planets.v1 in your EVE app and re-linking - "
        "CCP offers no read-only PI scope; the tool only ever reads.":
            "An: der PI-Reiter zeigt deine Planeten-Kolonien – "
            "Extraktor-Timer, was die Fabriken herstellen und was im Lager "
            "liegt (Menge, m³ und eine ISK-Schätzung). Braucht "
            "den Scope esi-planets.manage_planets.v1 in deiner "
            "EVE-Anwendung und Neu-Verlinken – CCP bietet keinen "
            "reinen Lese-Scope für PI; das Tool liest nur.",
        "planetary industry (PI)": "Planetare Industrie (PI)",
        "Switched on and saved. Add esi-planets.manage_planets.v1 to "
        "your EVE app, then re-link your character (Characters tab).":
            "Eingeschaltet und gespeichert. Füge "
            "esi-planets.manage_planets.v1 in deiner EVE-Anwendung hinzu "
            "und verlinke dann deinen Charakter neu (Reiter Charaktere).",
        # ---- Kopfzeile ----
        "Hub: ": "Hub: ",
        "Structure": "Struktur",
        "Market scan": "Markt-Scan",
        # ZWEI KNOEPFE, ZWEI WIRKUNGEN (17.09.2026): "Load recipes" laedt die
        # SDE (Rezeptdaten), "Load blueprints" holt die eigenen Blaupausen
        # aus ESI. Vorher hiessen beide "Load blueprints" - und die deutsche
        # Fassung nannte auch die Blaupausen-Seite "Baurezepte laden".
        "Load SDE": "SDE laden",
        "Load blueprints": "Blaupausen laden",
        # Reprocessing (1.0.9): Skill-Stufen nur im Tooltip des Charakters.
        "Reprocessing skills: {r} / Efficiency {e}": "Reprocessing-Skills: {r} / Efficiency {e}",
        # Reprocessing, Weg B (18.09.2026): Karte in der Rezeptstruktur und
        # Zeilen im Materialien-Tab.
        "Reprocessing": "Reprocessing",
        "NPC station": "NPC-Station",
        "NPC station (50 %)": "NPC-Station (50 %)",
        "Buy compressed ore instead of minerals": "Komprimiertes Erz statt Minerale kaufen",
        "Tax":
            "Steuer",
        "Reprocessing tax of the structure (set by its owner; shown in the game's reprocessing window). Charged on the value of the output materials - it reduces the ore saving and the reprocessing credit.":
            "Reprocessing-Steuer der Struktur (vom Besitzer festgelegt; steht im Reprocessing-Fenster des Spiels). Sie f\u00e4llt auf den Wert der Ausg\u00e4nge an \u2013 sie mindert die Erz-Ersparnis und die Reprocessing-Gutschrift.",
        "Reprocess at": "Reprocessen bei",
        "Detects the reprocessing implants (Zainou 'Beancounter' Reprocessing RX-801/802/804) of all linked characters via ESI. Needs the implant scope (Settings \u2192 \u201eImplant manufacturing bonus\u201c \u2192 On + relink). The bonus goes into the yield and the character choice.":
            "Erkennt die Reprocessing-Implantate (Zainou 'Beancounter' Reprocessing RX-801/802/804) aller verkn\u00fcpften Charaktere per ESI. Braucht den Implantat-Scope (Einstellungen \u2192 \u201eImplant manufacturing bonus\u201c \u2192 An + neu verkn\u00fcpfen). Der Bonus geht in Ausbeute und Charakterwahl ein.",
        "no reprocessing implant detected": "kein Reprocessing-Implantat erkannt",
        "No reprocessing implant data \u2013 run \u201eLoad SDE\u201c once.":
            'Keine Reprocessing-Implantat-Daten – einmal „SDE laden“ drücken.',
        "{n} reprocessing implant(s) detected \u2713": "{n} Reprocessing-Implantat(e) erkannt \u2713",
        "Where the ore is reprocessed. Refineries (Athanor/Tatara) get their bonus and reprocessing rig from the structure list; an NPC station has a flat 50 % base.":
            "Wo das Erz reprocesst wird. Refineries (Athanor/Tatara) bekommen Bonus und Reprocessing-Rig aus der Strukturliste; eine NPC-Station hat fest 50 % Basis.",
        "No reprocessing data for this structure – run „Load SDE“ once (Setup).":
            'Keine Reprocessing-Daten für diese Struktur – einmal „SDE laden“ drücken (Setup).',
        "Structure base {pct} %": "Struktur-Basis {pct} %",
        "Not enough at the hub (order book, available / needed): {liste} \u2013 the rest is priced at the most expensive order, you may have to buy elsewhere or wait.":
            "Zu wenig am Hub (Orderbuch, da / gebraucht): {liste} \u2013 der Rest ist zum teuersten Angebot bewertet, du musst evtl. woanders kaufen oder warten.",
        "Reprocessing: no structure data – run „Load SDE“ once (Setup).":
            'Reprocessing: keine Strukturdaten – einmal „SDE laden“ drücken (Setup).',
        "Reprocessing could not be calculated – see fehler.log.":
            "Reprocessing konnte nicht berechnet werden – siehe fehler.log.",
        "Buy the compressed ore, reprocess it with the named character at this structure \u2013 then the minerals are in stock for the stages below. Ore is reprocessed in batches of 100; the number in the Runs column is the number of batches.":
            "Das komprimierte Erz kaufen und mit dem genannten Charakter an dieser Struktur reprocessen \u2013 dann liegen die Minerale f\u00fcr die Stufen darunter im Bestand. Erz wird in Bl\u00f6cken von 100 reprocesst; die Zahl in der Runs-Spalte ist die Anzahl Bl\u00f6cke.",
        "{n} batches": "{n} Bl\u00f6cke",
        "Best reprocessing character for these ores (skills x implant) \u2013 log in with this one.":
            "Bester Reprocessing-Charakter f\u00fcr diese Erze (Skills x Implantat) \u2013 mit dem einloggen.",
        "What the ore yields for this plan; the rest is surplus (right).":
            "Was das Erz f\u00fcr diesen Plan liefert; der Rest ist \u00dcberschuss (rechts).",
        "Click copies {r} \u2013 paste it into the quantity field in game (Ctrl+V).":
            "Klick kopiert {r} \u2013 ins Mengenfeld im Spiel einf\u00fcgen (Strg+V).",
        "{n} batches of {p} units. Yield {pct} % with this character at this structure.\nTick = reprocessed: from then on the minerals must be in stock and the ore no longer counts as needed.":
            "{n} Bl\u00f6cke zu {p} St\u00fcck. Ausbeute {pct} % mit diesem Charakter an dieser Struktur.\nHaken = reprocesst: ab dann m\u00fcssen die Minerale im Bestand liegen, das Erz z\u00e4hlt nicht mehr als Bedarf.",
        "\u267b only {rest} of {total} still needed \u2013 the other minerals are already in stock":
            "\u267b nur noch {rest} von {total} n\u00f6tig \u2013 die \u00fcbrigen Minerale liegen schon im Lager",
        "Most of the minerals this ore was planned for are already in stock for this plan. Only the remainder has to be bought and reprocessed (whole batches); the shopping list counts only this remainder.":
            "Ein Gro\u00dfteil der Minerale, f\u00fcr die dieses Erz geplant war, liegt f\u00fcr diesen Plan schon im Lager. Nur der Rest muss gekauft und verarbeitet werden (volle Portionen); die Einkaufsliste z\u00e4hlt nur diesen Rest.",
        "only {n} of {m} batches still needed \u2013 the rest of its minerals is already in stock":
            "nur noch {n} von {m} Portionen n\u00f6tig \u2013 der Rest seiner Minerale liegt schon im Lager",
        "Buy and reprocess only this many batches - the minerals the other batches would yield are already in stock for this plan. The shopping list counts only this remainder.":
            "Nur noch so viele Portionen kaufen und verarbeiten \u2013 die Minerale der \u00fcbrigen Portionen liegen f\u00fcr diesen Plan schon im Lager. Die Einkaufsliste z\u00e4hlt nur diesen Rest.",
        "NOT ENOUGH ORE for the planned reprocessing \u2013 these minerals will be missing later:":
            "ZU WENIG ERZ f\u00fcr das geplante Reprocessing \u2013 diese Minerale werden sp\u00e4ter fehlen:",
        "{ore}: {have} of {need} in the hangar \u2013 {miss} short ({pct} %)":
            "{ore}: {have} von {need} im Hangar \u2013 {miss} zu wenig ({pct} %)",
        "about {n} {mat} will be missing":
            "etwa {n} {mat} werden fehlen",
        "Buy the missing ore (or the minerals directly) \u2013 ore from contracts, mining or a corp mate counts too, this check looks at the hangar, not at your purchases.":
            "Kaufe das fehlende Erz nach (oder die Minerale direkt) \u2013 Erz aus Vertr\u00e4gen, eigenem Abbau oder von einem Corp-Kameraden z\u00e4hlt genauso mit: diese Pr\u00fcfung schaut in den Hangar, nicht auf deine K\u00e4ufe.",
        "from reprocessing \u267b \u00b7 {n} units": "aus Reprocessing \u267b \u00b7 {n} St\u00fcck",
        "from compressed ore \u267b \u00b7 {ore}": "aus komprimiertem Erz \u267b \u00b7 {ore}",
        "buy \u00b7 partly from compressed ore \u267b": "kaufen \u00b7 teils aus komprimiertem Erz \u267b",
        "Unrefined reaction": "Unrefined-Reaktion",
        "Unrefined reactions": "Unrefined-Reaktionen",
        "on blacklist \u2013 provided, not bought":
            "auf der Blacklist \u2013 wird gestellt, nicht gekauft",
        "incl. freight":
            "inkl. Fracht",
        "no compressed ore is cheaper":
            "kein komprimiertes Erz ist g\xfcnstiger",
        "Compressed ore the plan buys instead of minerals \u2013 reprocessed at {struct}.":
            "Komprimiertes Erz, das der Plan statt Mineralen kauft \u2013 reprocesst an {struct}.",
        "saves {isk} \xb7 {n} ores":
            "spart {isk} \xb7 {n} Erze",
        "no unrefined reaction is cheaper":
            "keine Unrefined-Reaktion ist g\xfcnstiger",
        "reprocess":
            "reprocessen",
        "Reprocessing gives for this plan ({pct} % yield):\n{out}":
            "Reprocessing ergibt f\xfcr diesen Plan ({pct} % Ausbeute):\n{out}",
        "{n} intermediates via unrefined reaction":
            "{n} Zwischenmaterialien \xfcber Unrefined-Reaktion",
        "Compressed ore checked: {ore} would be {pct} % more expensive than buying the mineral.":
            "Komprimiertes Erz gepr\xfcft: {ore} w\xe4re {pct} % teurer als der Kauf des Minerals.",
        # emm491: der Markt gibt das Erz nicht her - der Grund ist der
        # Markt, nicht der Preis.
        "Compressed ore checked: not enough {ore} on sell orders at the hub - the rest stays bought as mineral.":
            "Komprimiertes Erz gepr\xfcft: von {ore} liegt zu wenig auf den Sell-Orders am Hub – der Rest bleibt als Mineral gekauft.",
        "market short of {n} ore(s)":
            "Markt hat zu wenig von {n} Erz(en)",
        "Compressed ore \u267b":
            "Komprimiertes Erz \u267b",
        "Builds intermediates via their \u201eUnrefined \u2026 Reaction Formula\u201c when that is cheaper per unit than the normal reaction or buying.\nYield: 50 % \xd7 Scrapmetal Processing. The returned input is credited but stays on the shopping list.\nNeeds: hub scan + \u201eLoad skills\u201c.":
            "Baut Zwischenmaterialien \xfcber ihre \u201eUnrefined \u2026 Reaction Formula\u201c, wenn das je St\xfcck g\xfcnstiger ist als normale Reaktion oder Kauf.\nAusbeute: 50 % \xd7 Scrapmetal Processing. Der R\xfcckl\xe4ufer wird gutgeschrieben, bleibt aber auf der Einkaufsliste.\nBraucht: Hub-Scan + \u201eSkills laden\u201c.",
        "Buys compressed ore instead of a mineral when the ore is cheaper \u2013 with your yield (structure, rig, skills). By-products count as far as the plan needs them. Batches of 100.\nNeeds: hub scan + \u201eLoad skills\u201c.":
            "Kauft komprimiertes Erz statt eines Minerals, wenn das Erz g\xfcnstiger ist \u2013 mit deiner Ausbeute (Struktur, Rig, Skills). Nebenprodukte z\xe4hlen, soweit der Plan sie braucht. Bl\xf6cke zu 100.\nBraucht: Hub-Scan + \u201eSkills laden\u201c.",
        "Unrefined: 50 % \xd7 Scrapmetal Processing \u2013 no skills loaded":
            "Unrefined: 50 % \xd7 Scrapmetal Processing \u2013 keine Skills geladen",
        "Unrefined: {pct} % \xb7 {char} (50 % \xd7 Scrapmetal Processing, structure does not apply)":
            "Unrefined: {pct} % \xb7 {char} (50 % \xd7 Scrapmetal Processing, Struktur z\xe4hlt nicht)",
        "After the reaction: reprocess the unrefined products with the named character (any station or structure) \u2013 only then is the intermediate material in stock for the next stage. The returned input (surplus, right) comes back here as well.":
            "Nach der Reaktion: die Unrefined-Produkte mit dem genannten Charakter reprocessen (beliebige Station oder Struktur) \u2013 erst dann liegt das Zwischenmaterial f\xfcr die n\xe4chste Stufe im Bestand. Der R\xfcckl\xe4ufer (\xdcberschuss, rechts) kommt hier ebenfalls zur\xfcck.",
        "Base 50 % \xd7 Scrapmetal Processing":
            "Basis 50 % \xd7 Scrapmetal Processing",
        "{n} units from the reaction stage above. Yield {pct} % with this character: 50 % \xd7 Scrapmetal Processing \u2013 structure, rig and ore skills do not apply here.\nTick = reprocessed (progress mark only).":
            "{n} St\xfcck aus der Reaktionsstufe dar\xfcber. Ausbeute {pct} % mit diesem Charakter: 50 % \xd7 Scrapmetal Processing \u2013 Struktur, Rig und Erz-Skills z\xe4hlen hier nicht.\nHaken = reprocesst (nur Fortschrittsmarke).",
        "Use unrefined reactions where cheaper":
            "Unrefined-Reaktionen nutzen, wo g\xfcnstiger",
        "Input material that comes back when the unrefined products are reprocessed \u2013 credited at the hub price. It stays on the shopping list because it returns only after the reaction.":
            "Input-Material, das beim Reprocessing der Unrefined-Produkte zur\xfcckkommt \u2013 zum Hub-Preis gutgeschrieben. Es bleibt auf der Einkaufsliste, weil es erst nach der Reaktion zur\xfcckkommt.",
        "Returned after reprocessing (credit): ":
            "R\xfcckl\xe4ufer aus Reprocessing (Gutschrift): ",
        "via {formula} \u267b":
            "\xfcber {formula} \u267b",
        "Reprocessing of unrefined products":
            "Reprocessing der Unrefined-Produkte",
        "Unrefined reaction not cheaper for: {liste}":
            "Unrefined-Reaktion nicht g\xfcnstiger f\xfcr: {liste}",
        "\u2212 Returned (reprocessing)":
            "\u2212 R\xfcckl\xe4ufer (Reprocessing)",
        "Covered by reprocessing compressed ore (run planner, stage 0) \u2013 nothing to buy. Once the ore is reprocessed and ticked there, the minerals must lie in stock.":
            "Gedeckt durch Reprocessing von komprimiertem Erz (Runplaner, Stufe 0) \u2013 nichts zu kaufen. Sobald das Erz reprocesst und dort abgehakt ist, m\u00fcssen die Minerale im Bestand liegen.",
        "Character:": "Charakter:",
        "EVE data": "EVE-Daten",
        "Updates": "Updates",
        "Donate": "Spenden",
        # Funfact (emm570)
        "Funfact": "Funfact",
        "What you have built and traded with Eve MoMa - with a text to share on Discord.":
            "Was du mit Eve MoMa gebaut und gehandelt hast - mit einem Text zum Teilen auf Discord.",
        "What you have built and traded with Eve MoMa":
            "Was du mit Eve MoMa gebaut und gehandelt hast",
        "BUILT": "GEBAUT",
        "TRADES": "HANDEL",
        "since {seit}": "seit {seit}",
        "Copy for Discord": "F\u00fcr Discord kopieren",
        "Copied - paste it into Discord.": "Kopiert - in Discord einf\u00fcgen.",
        "Nothing completed yet - mark a build plan as done, or let ESI see it finished.":
            "Noch nichts abgeschlossen - markiere einen Bauplan als fertig oder lass ESI ihn fertig sehen.",
        "No sales recorded yet.": "Noch keine Verk\u00e4ufe erfasst.",
        "Daytrades": "Daytrades",
        "Swingtrades": "Swingtrades",
        "Build profit": "Bau-Gewinn",
        "PROFIT": "GEWINN",
        "Collapse": "Einklappen",
        "Expand": "Ausklappen",
        "Trade profit": "Handelsgewinn",
        "Total trades": "Trades gesamt",
        "Your trades only: in the Profits tab with \"All characters\", period \"All\" and \"Profit from\" set to trades. The full number there also contains the items you built and sold.": "Nur dein Handel: im Gewinne-Tab mit \"Alle Charaktere\", Zeitraum \"Alle\" und \"Gewinn aus\" auf Handel. Die volle Zahl dort enth\u00e4lt auch, was du gebaut und verkauft hast.",
        "Estimated profit of your completed build plans, as in the profit overview ({n} plan(s) without an estimate).": "Geschätzter Gewinn deiner abgeschlossenen Baupläne, wie in der Gewinn-Übersicht ({n} Plan/Pläne ohne Schätzung).",
        "Daytrade = bought through your own buy order, swing = bought from sell orders.":
            "Daytrade = \u00fcber die eigene Buy-Order gekauft, Swing = aus Sell-Orders gekauft.",
        "Daytrade = bought through your own buy order, swing = bought from sell orders. {n} sale(s) have no order data from that time and are estimated by holding time (under 24 h = daytrade).":
            "Daytrade = \u00fcber die eigene Buy-Order gekauft, Swing = aus Sell-Orders gekauft. {n} Verkauf/Verk\u00e4ufe haben keine Order-Daten aus der Zeit und sind \u00fcber die Haltedauer gesch\u00e4tzt (unter 24 h = Daytrade).",
        "Ships": "Schiffe",
        "Modules": "Module",
        "Ammo & Charges": "Munition & Ladungen",
        "Drones": "Drohnen",
        "Fighters": "J\u00e4ger",
        "Implants & Boosters": "Implantate & Booster",
        "Subsystems": "Subsysteme",
        "Structures": "Strukturen",
        "Deployables": "Deployables",
        # ---- Portfolio ----
        "Search \u2026": "Suchen \u2026",
        "Refresh": "Aktualisieren",
        "Columns": "Spalten",
        "All characters": "Alle Charaktere",
        "Total assets": "Gesamtverm\u00f6gen",
        "Wallet": "Kontostand",
        "Unrealised P/L": "Unrealisiert P/L",
        "Ready to sell": "Verkaufsbereit",
        "Containers": "Container",
        # ---- Tabellenkoepfe Portfolio ----
        "Item": "Item",
        "Qty": "Menge",
        "\u00d8 buy": "\u00d8-Kauf",
        "Oldest buy": "\u00c4ltester Kauf",
        "Sell @ hub": "Sell @ Hub",
        "Net/unit": "Netto/Stk",
        "Margin %": "Marge %",
        "Status": "Status",
        "Orders": "Orders",
        "Best sale": "Optimaler Verkauf",
        "\u00d8 buy +fees": "\u00d8-Kauf +Geb.",
        "Market value minus ask price, after sales tax (and broker fee "
        "when you sell with your own sell order).":
            "Marktwert minus Preis, nach Sales Tax (und Broker Fee, wenn du "
            "\u00fcber eine eigene Sell-Order verkaufst).",
        "After sales tax, broker fee, freight and {isk} for changing the "
        "price of your sell orders. Only changes your wallet proves are "
        "counted - EVE shows the last one per order.":
            "Nach Sales Tax, Broker Fee, Fracht und {isk} f\u00fcrs \u00c4ndern "
            "deiner Sell-Orders. Gez\u00e4hlt wird nur, was dein Wallet belegt "
            "- EVE zeigt je Order die letzte \u00c4nderung.",
        "Includes {isk} paid for changing the price of your sell orders.":
            "Darin {isk} f\u00fcrs \u00c4ndern des Preises deiner Sell-Orders.",
        "\u26a0 No sell order at the chosen sales hub for: {items}. For these "
        "the price of the scanned hub counts.":
            "\u26a0 Keine Sell-Order am gew\u00e4hlten Verkaufsort f\u00fcr: "
            "{items}. F\u00fcr diese z\u00e4hlt der Preis des gescannten Hubs.",
        "In sell order at": "In Sell-Order zu",
        # ---- Zustaende ----
        "● SELL": "● VERKAUFEN",
        # emm1899: was im Hangar einem Bauplan gehoert
        "● Build material": "● Bau-Material",
        "{plan} still needs this material, so it is not counted "
        "as a trade item. Once it is used in a job or the plan is "
        "done, this changes by itself. Right-click to count it as "
        "a trade item.":
            "{plan} braucht dieses Material noch, darum zählt es nicht als "
            "Handelsware. Ist es verbaut oder der Plan fertig, ändert sich "
            "das von selbst. Rechtsklick: als Handelsware zählen.",
        "For {plan}": "Für {plan}",
        "Of that {value} is build material for your build plans.":
            "Davon sind {value} Material für deine Baupläne.",
        "Count as trade item": "Als Handelsware zählen",
        "Count as build material": "Als Bau-Material zählen",
        "{name} counts as a trade item.": "{name} zählt als Handelsware.",
        "{name} counts as build material.": "{name} zählt als Bau-Material.",
        "{n} item(s) here are material for your build plans and are "
        "not listed.":
            "{n} Item(s) hier sind Material für deine Baupläne und stehen "
            "nicht in der Liste.",
        "● Hold": "● Halten",
        # emm913: eigener Zustand statt "Halten".
        "● no purchase price": "● ohne Einkaufspreis",
        "MoMa does not know what you paid for this item (bought "
        "before MoMa, built, looted or from a contract) - so there "
        "is no margin and no advice, and on its own this item can "
        "never switch to SELL. As soon as a purchase of this item "
        "shows up in your wallet, this changes by itself.":
            "MoMa kennt deinen Einkaufspreis f\u00fcr dieses Item nicht (vor "
            "MoMa gekauft, gebaut, gelootet oder aus einem Vertrag) - darum "
            "keine Marge und kein Rat, und von allein kann dieser Posten nie "
            "auf VERKAUFEN wechseln. Sobald ein Kauf dieses Items in deiner "
            "Wallet auftaucht, \u00e4ndert sich das von selbst.",
        # emm933: Doctrines - Verlauf und Bau-Rangliste.
        "Press „Fetch market“ first.":
            'Zuerst „Markt abrufen“ drücken.',
        "Coverage history: {first} % \u2192 {last} % over {n} market fetches.":
            "Deckungs-Verlauf: {first} % \u2192 {last} % \u00fcber {n} Marktabrufe.",
        "Build ranking": "Bau-Rangliste",
        "Nothing missing with a build profit number.":
            "Nichts fehlt, das eine Baugewinn-Zahl hat.",
        "Total profit": "Gewinn gesamt",
        "{n} missing \u00d7 {gw} build profit per unit":
            "{n} fehlend \u00d7 {gw} Baugewinn je St\u00fcck",
        # emm932: Doctrines - eine Zeile je Doctrine.
        "{name} \u00b7 {n} ship(s)": "{name} \u00b7 {n} Schiff(e)",
        "weakest ship: {fits}/{ziel} ships":
            "schw\u00e4chstes Schiff: {fits}/{ziel} Schiffe",
        # emm931: Doctrines - Anzahl je Schiff.
        "per ship": "pro Schiff",
        "How many of this item ONE ship of the doctrine needs (all fits "
        "added up) - the build profit per ship counts it this many times.":
            "Wie viele davon EIN Schiff der Doctrine braucht (alle Fits "
            "zusammen) - der Baugewinn je Schiff z\u00e4hlt es so oft.",
        # emm930: Doctrines - Baugewinn je Schiff.
        "build profit per ship: {isk}": "Baugewinn je Schiff: {isk}",
        "Build profit/unit times quantity per ship, summed. {n} "
        "position(s) without a number (not buildable, no build cost or no "
        "sell order at the hub) are NOT in it.":
            "Baugewinn/Stk mal Menge je Schiff, aufsummiert. {n} "
            "Position(en) ohne Zahl (nicht baubar, keine Baukosten oder "
            "keine Sell-Order am Hub) sind NICHT enthalten.",
        # emm929: Market Stats - Anzahl, nur baubare.
        "Only buildable": "Nur baubare",
        "Only items you can build (with a recipe) \u2013 the list then "
        "shows the top items among those.":
            "Nur Items, die du bauen kannst (mit Rezept) \u2013 die Liste "
            "zeigt dann die besten davon.",
        # emm926: Order update - Mindestgewinn-Preis bei Verlust.
        "Min profit": "Min. Gewinn",
        "Copy {price} – the lowest price that still earns {pct} % net "
        "(after tax, broker and relist fees). Not the cheapest on the "
        "market, but no loss.":
            "{price} kopieren – der niedrigste Preis, der noch {pct} % "
            "netto bringt (nach Steuer, Broker und Relist-Gebühren). "
            "Nicht der billigste am Markt, aber kein Verlust.",
        # emm925: Market-Stats-Listen als Tabelle.
        "Trades/day": "Abschl\u00fcsse/Tag",
        "Units/day": "St\u00fcck/Tag",
        "ISK/day": "ISK/Tag",
        "Build profit/unit": "Baugewinn/Stk",
        # emm924: Baugewinn je Stueck in Market Stats.
        "Build profit per unit: sells here for {sell} ({net} after tax and "
        "broker), build cost {cost} with material prices from {hub}.":
            "Baugewinn je St\u00fcck: verkauft hier f\u00fcr {sell} ({net} "
            "nach Steuer und Broker), Baukosten {cost} mit Materialpreisen "
            "aus {hub}.",
        # emm922: Top-Handelsware je Ort.
        "top traded items here": "Top-Handelsware hier",
        "Nothing here was traded in the region in the last {n} days "
        "\u2013 or no scan yet.":
            "Nichts davon wurde in den letzten {n} Tagen in der Region "
            "gehandelt \u2013 oder noch kein Scan.",
        "Ranked by ISK traded AND number of trades in the region over {n} "
        "days, weighted equally - an item must move a lot of ISK and sell "
        "often. Only items with sell orders here. The market history does "
        "not tell sales from sell orders apart from sales into buy orders.":
            "Rangfolge nach ISK-Umsatz UND Zahl der Abschl\u00fcsse in der "
            "Region \u00fcber {n} Tage, gleich gewichtet - ein Item muss viel "
            "ISK bewegen und oft verkauft werden. Nur Items mit Sell-Orders "
            "hier. Die Markthistorie trennt Verk\u00e4ufe aus Sell-Orders "
            "nicht von Verk\u00e4ufen in Buy-Orders.",
        # emm921: Market Stats - meister ISK-Umsatz je Region.
        "most ISK traded here (last {n} days)":
            "größter ISK-Umsatz hier (letzte {n} Tage)",
        "No price history known for this region yet \u2013 run a market "
        "scan there.":
            "F\u00fcr diese Region ist noch keine Preishistorie bekannt "
            "\u2013 dort einmal einen Marktscan machen.",
        "{isk} ISK traded in {span} days, on {days} of them":
            "{isk} ISK gehandelt in {span} Tagen, an {days} davon",
        # emm912: Stock Locations nach Sorten.
        "{n} new location(s) with at least {k} different items "
        "found and switched ON: {namen}.":
            "{n} neue(r) Ort(e) mit mindestens {k} verschiedenen Items "
            "gefunden und EINgeschaltet: {namen}.",
        "Switch off crumb locations": "Kr\u00fcmel-Orte ausschalten",
        "Switches off every location that is on but holds fewer than "
        "{k} different items - a single ship, one contract. Your other "
        "switches stay as they are.":
            "Schaltet jeden eingeschalteten Ort aus, an dem weniger als {k} "
            "verschiedene Items liegen - ein einzelnes Schiff, ein Vertrag. "
            "Deine \u00fcbrigen Schalter bleiben, wie sie sind.",
        "{n} location(s) with fewer than {k} different items switched "
        "off.":
            "{n} Ort(e) mit weniger als {k} verschiedenen Items "
            "ausgeschaltet.",
        "● on market": "● im Markt",
        # ---- Altersangaben in der Kopfzeile ----
        "Prices (live)": "Preise (live)",
        "Market scan": "Markt-Scan",
        "never": "nie",
        "just now": "gerade",
        "{n} min ago": "vor {n} Min.",
        "{n} h ago": "vor {n} Std.",
        "{n} d ago": "vor {n} Tg.",
        # ---- Strategie-Karte ----
        "Mode": "Modus",
        "Strategy": "Strategie",
        "Route & strategy": "Route & Strategie",
        "Preset": "Preset",
        "\u2014 Custom \u2014": "\u2014 Eigene Einstellung \u2014",
        # ---- Tabellenkoepfe Daytrade ----
        "Now (buy)": "Jetzt (Buy)",
        "Now (sell)": "Jetzt (Sell)",
        "\u00d8 price (window)": "\u00d8-Preis (Zeitraum)",
        "below \u00d8/drop/build %": "unter \u00d8/Drop/Bau %",
        "Build cost": "Baukosten",
        "Profit/unit": "Gewinn/Stk",
        "Build cost per unit": "Baukosten je St\u00fcck",
        "Profit per unit": "Gewinn je St\u00fcck",
        "After sales tax, broker fee, freight and extra costs.":
            "Nach Verkaufssteuer, Broker-Geb\u00fchr, Fracht und Zusatzkosten.",
        "Click: what one unit of each end product costs you":
            "Klick: was dich ein St\u00fcck jedes Endprodukts kostet",
        "Click: what one unit of each end product earns you":
            "Klick: was dir ein St\u00fcck jedes Endprodukts bringt",
        "End product of this plan": "Endprodukt dieses Plans",
        "Hide the end product of this plan": "Endprodukt dieses Plans zuklappen",
        "Show the end product of this plan: cost and profit per unit":
            "Endprodukt dieses Plans zeigen: Kosten und Gewinn je St\u00fcck",
        "\u00d8 daily vol": "\u00d8 Tagesvol",
        "Volat. %": "Volatil. %",
        "Days of stock": "Bestandstage",
        "Profit/day": "Gewinn/Tag",
        "Trend": "Trend",
        "Target price": "Zielpreis",
        "Exp. profit %": "Erw. Gewinn %",
        "Competitors": "Konkurrenz",
        "Sellable/day": "Einnehmbar/Tag",
        "Tradability": "Handelbar.",
        "Capital eff. %/day": "Kapital-Eff. %/Tag",
        # ---- Tabellenkoepfe Swing ----
        "below normal %": "unter Normal %",
        "Exp. profit/unit": "Erw. Gewinn/Stk",
        "Sell side %": "Verk.-Seite %",
        "Recovery": "Erholung",
        "~Hold time": "~Haltedauer",
        # ---- Feinfilter Daytrade ----
        "Category": "Kategorie",
        "Meta": "Meta",
        "Window": "Zeitfenster",
        "Min margin/drop %": "Min Marge/Drop %",
        "Min \u00d8 daily volume": "Min \u00d8-Tagesvolumen",
        "Min profit/unit (ISK)": "Min Gewinn/Stk (ISK)",
        "Min margin": "Min Marge",
        "Min profit/day (ISK)": "Min Gewinn/Tag (ISK)",
        "Min buy-price share %": "Min Kaufpreis-Anteil %",
        "Max competitors (0=\u221e)": "Max Konkurrenten (0=\u221e)",
        "Min tradability": "Min Handelbarkeit",
        "Min buy fill %": "Min Buy-F\u00fcllung %",
        "Both sides daily %": "Beide Seiten t\u00e4gl. %",
        "Min depth at best price": "Min Tiefe am Bestpreis",
        "Max % above normal (0=\u221e)": "Max % \u00fcber Normal (0=\u221e)",
        "Max price spike \u2191 (0=\u221e)": "Max Preis-Sprung \u2191 (0=\u221e)",
        "Min units/day realistic (0=\u221e)": "Min St\u00fcck/Tag realist. (0=\u221e)",
        "Min volatility %": "Min Volatilit\u00e4t %",
        "Max days of stock (0=\u221e)": "Max Bestandstage (0=\u221e)",
        "Downtrend": "Abw\u00e4rtstrend",
        # ---- Feinfilter Swing ----
        "Min below normal %": "Min unter Normal %",
        "Max below normal %": "Max unter Normal %",
        "Min exp. profit %": "Min erw. Gewinn %",
        "Min exp. profit (ISK/unit)": "Min erw. Gewinn (ISK/Stk)",
        "Min exp. profit/day (ISK)": "Min erw. Gewinn/Tag (ISK)",
        "profit per day too small": "Gewinn pro Tag zu klein",
        "Minimum expected profit PER DAY on recovery: profit per unit \u00d7 the units you can realistically sell per day (daily volume \u00f7 sell competitors+1). Lets cheap mass goods through that the per-unit floor would kill. 0 = off.":
            "Mindest-Gewinn PRO TAG bei Erholung: Gewinn je St\u00fcck \u00d7 die St\u00fcckzahl, die du pro Tag realistisch verkaufen kannst (Tagesvolumen \u00f7 Verk\u00e4ufer+1). L\u00e4sst billige Massenware durch, die der Boden je St\u00fcck aussortieren w\u00fcrde. 0 = aus.",
        "Bulk goods \u00b7 cheap, huge volume":
            "Massenware \u00b7 billig, riesiges Volumen",
        "Cheap mass goods (ore, minerals, ammo, commodities) with a small dip: only a few ISK per unit, but at huge daily volume that is real ISK per day. Gated by profit per DAY, not per unit.":
            "Billige Massenware (Erz, Minerale, Munition, Commodities) mit kleinem R\u00fccksetzer: nur wenige ISK je St\u00fcck, bei riesigem Tagesvolumen aber echtes ISK pro Tag. Gefiltert wird nach Gewinn pro TAG, nicht je St\u00fcck.",
        "Min sellable/day (0=\u221e)": "Min verkaufbar/Tag (0=\u221e)",
        "Price from": "Preis ab",
        "Price to (0=\u221e)": "Preis bis (0=\u221e)",
        # ---- Bauen-Reiter ----
        "Find blueprints": "Blaupausen suchen",
        "Delete": "L\u00f6schen",
        "Close": "Schlie\u00dfen",
        "Minimize": "In die Taskleiste",
        "Maximize": "Vergr\u00f6\u00dfern",
        "Restore size": "Wieder verkleinern",
        "Reset": "Zur\u00fccksetzen",
        "Resets everything in this build plan to the defaults (asks first). Your saved plan only changes when you save again.":
            "Setzt alles in diesem Bauplan auf Standard zur\u00fcck (fragt vorher). Dein gespeicherter Plan \u00e4ndert sich erst, wenn du wieder speicherst.",
        "Reset build plan?": "Bauplan zur\u00fccksetzen?",
        "Do you really want to reset everything in \u201e{name}\u201c to the defaults?":
            "Willst du wirklich alles in \u201e{name}\u201c auf Standard zur\u00fccksetzen?",
        "Plan frozen \u2013 unfreeze first (button \u201ePlan frozen \u2026\u201c at the top), then reset.":
            "Plan eingefroren \u2013 erst auftauen (Knopf \u201ePlan eingefroren \u2026\u201c oben), dann zur\u00fccksetzen.",
        
        
        "Optimal quantity": "Optimale Menge",
        "Estimate capital build cost": "Capital-Baukosten sch\u00e4tzen",
        "Load everything from ESI": "Alles aus ESI laden",
        "Build margin": "Bau-Marge",
        "Min build margin %": "Min Bau-Marge %",
        "Rating": "Bewertung",
        "Ship": "Schiff",
        "Contract reference": "Contract-Referenz",
        "Build location (structure)": "Bau-Ort (Struktur)",
        "Blueprints per stage": "Blaupausen je Stufe",
        "Build characters": "Bau-Charaktere",
        "Recipe structure": "Rezept-Struktur",
        "Hulls": "H\u00fcllen",
        "Datacores and decryptors": "Datacores und Decryptoren",
        "Other blueprints (ME/TE)": "Andere Blaupausen (ME/TE)",
        "Only build structures": "Nur Bau-Strukturen",
        "Everywhere (all locations)": "\u00dcberall (alle Orte)",
        "Total profit": "Gewinn gesamt",
        "Gross profit (before fees)": "Rohgewinn gesamt (ohne Geb\u00fchren)",
        "Margin": "Marge",
        "Material": "Material",
        "Required": "Ben\u00f6tigt",
        "Owned": "Besitze",
        "Pasted": "Eingef\u00fcgt",
        "Missing": "Fehlt",
        "Apply": "\u00dcbernehmen",
        "Paste stock": "Bestand einf\u00fcgen",
        "You do not need to paste stock \u2013 this tool works with ESI. Only if you do not want that.":
            "Du musst keinen Bestand einf\u00fcgen \u2013 dieses Tool arbeitet mit ESI. Nur wenn du das nicht m\u00f6chtest.",
        "Continue": "Weiter",
        "Load skills": "Skills laden",
        "Load implants": "Implantate laden",
        # ---- Dialoge: Update-Pruefung ----
        "Check for updates": "Auf Updates pr\u00fcfen",
        "You are up to date \u2705": "Du bist auf dem neuesten Stand \u2705",
        "Blueprints and build times are already loaded \u2013 no download "
        "needed.": "Baurezepte + Bauzeiten bereits geladen \u2013 kein "
                   "Download n\u00f6tig.",
        "Could not check the update status (no connection to EVE or "
        "Fuzzwork).": "Konnte den Update-Status nicht abrufen (keine "
                      "Verbindung zu EVE oder Fuzzwork).",
        # ---- Dialoge: Charaktere und ESI ----
        "No ESI access, or no characters linked.":
            "Kein ESI-Zugang oder keine verkn\u00fcpften Charaktere.",
        "No blueprints (BPO/BPC) of your own found for the items here.":
            "Keine eigenen Blaupausen (BPO/BPC) f\u00fcr die Items hier "
            "gefunden.",
        "No blueprints of your own found for items at this stage.":
            "Keine eigenen Blaupausen f\u00fcr Items dieser Stufe gefunden.",
        "Open in game": "Ingame \u00f6ffnen",
        "Open market in game": "Ingame-Markt \u00f6ffnen",
        "ORDERS RUNNING OUT":
            "ORDERS LAUFEN AUS",
        "Expiring within:":
            "Läuft aus in:",
        "Shows your open market orders whose time on the market ends within this many days.":
            "Zeigt deine offenen Markt-Orders, deren Zeit im Markt innerhalb so vieler Tage endet.",
        "Qty left":
            "Rest-Menge",
        "Time left":
            "Restzeit",
        "due now":
            "läuft jetzt aus",
        "{h} h {m} min":
            "{h} Std {m} Min",
        "Expires {datum}":
            "Läuft aus am {datum}",
        "No open order runs out within {n} days.":
            "Keine offene Order läuft innerhalb von {n} Tagen aus.",
        "Enable open in game": "Ingame \u00f6ffnen aktivieren",
        "Could not open the market in game.\n\n":
            "Konnte den Markt im Spiel nicht \u00f6ffnen.\n\n",
        # ---- Dialoge: Daten ----
        "Implant data missing": "Implantat-Daten fehlen noch",
        "Settings not readable": "Einstellungen nicht lesbar",
        "Price history missing": "Preisverl\u00e4ufe fehlen noch",
        "Could not open the build plan: ":
            "Konnte den Bauplan nicht \u00f6ffnen: ",
        # ---- Statuszeile ----
        "Computing deals \u2026 (the first run per hub loads the market "
        "history \u2013 cached and fast afterwards)":
            "Berechne Deals \u2026 (erster Lauf je Hub l\u00e4dt die "
            "Markthistorie \u2013 danach im Cache und schnell)",
        "Loading SDE database (once, ~140 MB) \u2026":
            "Lade SDE-Datenbank (einmalig ~140 MB) \u2026",
        "Gold search running \u2026": "Gold-Suche l\u00e4uft \u2026",
        "No character linked.": "Kein Charakter verkn\u00fcpft.",
        "Preset applied. First \u201eMarket scan\u201c, then "
        "\u201eLoad deals\u201c.":
            "Preset gesetzt. Erst \u201eMarkt-Scan\u201c, dann "
            "\u201eDeals laden\u201c.",
        "Checking open sell order prices \u2026":
            "Pr\u00fcfe offene Sell-Order-Preise \u2026",
        "All price histories for this hub are already loaded.":
            "Alle Preisverl\u00e4ufe dieses Hubs sind bereits geladen.",
        "Histories could not be loaded. Whatever was fetched stays saved.":
            "Verl\u00e4ufe konnten nicht geladen werden. Schon Geholtes "
            "bleibt gespeichert.",
        "Set up. Now use \u201eLink character\u201c.":
            "Eingerichtet. Jetzt \u201eCharakter verkn\u00fcpfen\u201c.",
        "The category/meta filter needs the SDE data \u2013 please run "
        "\u201eLoad SDE\u201c once.":
            "Kategorie-/Meta-Filter braucht die SDE-Daten \u2013 bitte "
            "einmal \u201eSDE laden\u201c.",
        # ---- Trichterzeile: warum so wenige Treffer? ----
        # DIESE ZEILE IST DIE WICHTIGSTE ERKLAERUNG IM WERKZEUG. Sie sagt,
        # WARUM nichts gefunden wurde - genau die Zeile, an der der Nutzer
        # auf dem frisch installierten Rechner haengen blieb.
        "{n} hits ({label}). ": "{n} Treffer ({label}). ",
        "{n} analysed": "{n} analysiert",
        "\u26a0 analysis error (please load again)":
            "\u26a0 Analyse-Fehler (bitte erneut laden)",
        "without price history": "ohne Preishistorie",
        "below volume": "unter Volumen",
        "too hard to trade": "zu schwer handelbar",
        "not traded on both sides daily": "nicht beidseitig t\u00e4glich",
        "buy side barely reached": "Buy-Seite kaum erreicht",
        "buy side rarely fills": "Buy-Seite f\u00fcllt selten",
        "too little movement": "zu wenig Schwankung",
        "stock too large (days of supply)":
            "Bestand zu gro\u00df (Tage-Vorrat)",
        "too much competition": "zu viel Konkurrenz",
        "ghost buy order (buy-price share)":
            "Geister-Buy-Order (Kaufpreis-Anteil)",
        "profit/unit too small": "Gewinn/Stk zu klein",
        "margin too small": "Marge zu klein",
        "profit/day too small": "Gewinn/Tag zu klein",
        "realistically too few units/day":
            "realistisch zu wenig St\u00fcck/Tag",
        "\u2191 just spiked (do not buy)":
            "\u2191 frisch hochgeschossen (nicht bekaufen)",
        "too far above normal price": "zu weit \u00fcber Normalpreis",
        "above normal price": "\u00fcber Normalpreis",
        "depth at best price too thin": "Tiefe am Bestpreis zu d\u00fcnn",
        "sell fill too small": "Sell-F\u00fcllung zu klein",
        "build cost not computable": "Baukosten nicht berechenbar",
        "below minimum margin": "unter Mindest-Marge",
        "\u26a0 ESI limit reached \u2013 histories are loading in the "
        "background, load again shortly":
            "\u26a0 ESI-Limit erreicht \u2013 Historien werden im "
            "Hintergrund nachgeladen, gleich erneut laden",
        "Double-click = history \u00b7 multi-select (Ctrl/Shift) + "
        "right-click = whole selection into the shopping list.":
            "Doppelklick = Verlauf \u00b7 Mehrfachauswahl (Strg/Shift) + "
            "Rechtsklick = ganze Auswahl in die Einkaufsliste.",
        # ---- Tooltips der Kopfzeile ----
        "Active trading place for all tabs (Daytrade, Swing, Industry). "
        "NPC hubs on top, your Upwell structures below. Scan "
        "again after switching.":
            "Aktiver Handelsplatz f\u00fcr alle Reiter (Daytrade, Swing, "
            "Bauen). NPC-Hubs oben, deine Upwell-Strukturen darunter. Beim "
            "Wechsel neu scannen.",
        "Scans the active hub (all buy/sell orders) \u2013 the basis for "
        "deals, swing candidates and industry. The first scan per hub "
        "loads a lot, then it is cached.":
            "Scannt den aktiven Hub (alle Buy/Sell-Orders) \u2013 die "
            "Grundlage f\u00fcr Deals, Swing-Kandidaten und Bauen. Erster "
            "Scan pro Hub l\u00e4dt viel, danach Cache.",
        "Loads the EVE database (SDE, ~140 MB, once) for category/meta "
        "filters, \u201ebelow build cost\u201c (swing) and the Industry "
        "tab. Stored locally afterwards.\n"
        "RIGHT-CLICK: deep-check values \u2013 compares every yield and "
        "ingredient amount against the game data.":
            "L\u00e4dt die EVE-Datenbank (SDE, ~140 MB, einmalig) f\u00fcr "
            "Kategorie-/Meta-Filter, \u201eUnter Baupreis\u201c (Swing) "
            "und den Bauen-Reiter. Danach lokal gespeichert.\n"
            "RECHTSKLICK: Werte tiefenpr\u00fcfen \u2013 vergleicht jede "
            "Ausbeute und Zutatenmenge gegen den Spielstand.",
        "Active character for ALL tabs (portfolio, profits, shopping and "
        "sell lists, order update \u2026). Every tab follows this choice "
        "automatically \u2013 you no longer pick one per tab.":
            "Aktiver Charakter f\u00fcr ALLE Reiter (Portfolio, Gewinne, "
            "Einkaufs-/Verkaufsliste, Order-Update \u2026). Beim Wechsel "
            "\u00fcbernehmen alle Tabs diesen Charakter automatisch \u2013 "
            "du musst ihn nicht mehr pro Reiter w\u00e4hlen.",
        "Checks whether EVE had an update (server version + blueprint data). If it changed: press \u201eLoad SDE\u201c again.\nDoes NOT check the program \u2013 use the button next to it.":
            "Pr\u00fcft, ob EVE ein Update hatte (Server-Version + Baurezepte-Daten). Bei \u00c4nderung: \u201eSDE laden\u201c erneut dr\u00fccken.\nPr\u00fcft NICHT das Programm \u2013 daf\u00fcr der Knopf daneben.",
        "Asks GitHub whether a newer version of the PROGRAM exists.\n"
        "Does NOT check the EVE data \u2013 use the button next to it.":
            "Fragt bei GitHub nach, ob es eine neuere Fassung des PROGRAMMS "
            "gibt.\nPr\u00fcft NICHT die EVE-Daten \u2013 daf\u00fcr der "
            "Knopf daneben.",
        "Deep-check values": "Werte tiefenpr\u00fcfen",
        "Compares every yield and ingredient amount of the loaded "
        "blueprints against the game data and reports what is out of date.":
            "Vergleicht jede Ausbeute und Zutatenmenge der geladenen "
            "Baurezepte gegen den Spielstand und meldet, wo etwas veraltet "
            "ist.",
        # ---- Tooltips: Daytrade-Feinfilter ----
        'Ready-made complete setting for the chosen mode: sets all filters in one click to target specific chances. As soon as you change something by hand, it switches to „Custom“.':
            'Fertige Komplett-Einstellung zum gewählten Modus: setzt alle Filter in einem Klick, um gezielt bestimmte Chancen zu finden. Sobald du danach etwas von Hand änderst, springt es auf „Eigene Einstellung“.',
        'Minimum quantity AT THE BEST price (both sides). A spread that only exists behind a throwaway 1-unit order is not a spread. 0 = off. Takes effect from the next market scan (older snapshots do not know the depth – then it deliberately does not filter instead of discarding everything).':
            'Mindest-Menge AM BESTEN Preis (beide Seiten). Ein Spread, der nur hinter einer 1-Stück-Wegwerf-Order existiert, ist keiner. 0 = aus. Greift erst ab dem nächsten Markt-Scan (ältere Snapshots kennen die Tiefe noch nicht - dann filtert er bewusst nicht, statt alles zu verwerfen).',
        'For the buy-and-hold strategy: hides items with a clear downtrend (falling knives), shows only sideways/rising ones that should return to the normal level.':
            'Für die Kaufen-Halten-Strategie: blendet Items mit klarem Abwärtstrend aus (fallende Messer), zeigt nur seitwärts/steigende, die zum Normalniveau zurückkehren dürften.',
        'Plausibility check for flips: the buy order price must be at least this percentage of the sell price. Excludes unrealistic „1 ISK ghost orders“ with fantasy margins. 40 % = only real, tradable spreads.':
            'Plausibilität für Flips: Der Kauf-Order-Preis muss mindestens so viel Prozent des Verkaufspreises betragen. Schließt unrealistische „1-ISK-Geister-Orders“ mit Fantasie-Marge aus. 40 % = nur echte, handelbare Spannen.',
        'Window for Ø price, volume and volatility.':
            'Zeitraum für Ø-Preis, Volumen und Volatilität.',
        'Minimum threshold in %: margin (flip), distance to the Ø (undervalued) or drop (bargain).':
            'Mindest-Schwelle in %: Marge (Flip), Abstand zum Ø (Unterbewertet) bzw. Drop (Schnäppchen).',
        'Minimum profit per unit in ISK. For large traders: filters out penny items despite good percentages.':
            'Mindest-Gewinn pro Stück in ISK. Für Groß-Trader: filtert Centartikel trotz guter Prozente raus.',
        'Days of stock: how many days the current stock lasts. High = flooded/sits for a long time. 0 = off.':
            'Bestandstage: wie viele Tage der aktuelle Bestand reicht. Hoch = überschwemmt/liegt lange. 0 = aus.',
        'Minimum swing range (high/low within the window). High = good for swing trading. 0 = off.':
            'Mindest-Schwankungsbreite (Hoch/Tief im Zeitfenster). Hoch = gut für Swing-Trading. 0 = aus.',
        'Max competition: hides items with more than this many competing orders. Little competition = you hold the top order more easily and are not constantly undercut (every repricing costs a relist fee). 0 = off.':
            'Max. Konkurrenz: blendet Items mit mehr als so vielen konkurrierenden Orders aus. Wenig Konkurrenz = du hältst leichter die Top-Order und wirst nicht ständig überboten (jede Neupreisung kostet Relist-Gebühr). 0 = aus.',
        'Min units/day you REALISTICALLY flip (daily volume ÷ competitors+1). 0 = off. Filters the „1-unit traps“: items where too much competition leaves you almost nothing – but keeps low-competition niches.':
            'Min Stück/Tag, die du REALISTISCH flippst (Tagesvolumen ÷ Konkurrenz+1). 0 = aus. Filtert die „1-Stück-Fallen“: Items, bei denen du wegen zu viel Konkurrenz kaum etwas abbekommst – behält aber konkurrenzarme Nischen.',
        # ---- Tooltips: Swing Trade ----
        'Ready-made filter setting for the chosen strategy: sets all filters in one click. As soon as you change something by hand, it switches to „Custom“.':
            'Fertige Filter-Einstellung zur gewählten Strategie: setzt alle Filter in einem Klick. Sobald du danach etwas von Hand änderst, springt es auf „Eigene Einstellung“.',
        'Upper limit: items further below normal than this are hidden – such extreme gaps are almost always data errors, not real dips.':
            'Obergrenze: Items, die weiter als dieser Wert unter Normal liegen, werden ausgeblendet – solche extremen Abstände sind fast immer Datenfehler, keine echten Dips.',
        'Minimum share of trading that (estimated) runs through SELL orders. High = your sell order fills well. Low = trading happens almost only on buy orders – your sell order sits. 0 = off.':
            'Mindest-Anteil des Handels, der (geschätzt) an SELL-Orders läuft. Hoch = deine Verkaufs-Order füllt sich gut. Niedrig = es wird fast nur an Buy-Orders gehandelt – deine Sell-Order bleibt liegen. 0 = aus.',
        'Minimum expected profit after fees if the item returns to its normal level.':
            'Mindest-erwarteter Gewinn nach Gebühren, wenn das Item zum Normalniveau zurückkehrt.',
        'Max days of stock: a high value means flooded. 0 = off.':
            'Max Bestandstage: hoher Wert = überschwemmt. 0 = aus.',
        'Window used to determine the normal level and the trend.':
            'Zeitraum, über den Normalniveau und Trend bestimmt werden.',
        'Exit liquidity: how many units per day you can realistically SELL again (daily volume ÷ sell competitors+1). Stops you sitting on stock the market barely absorbs. 0 = off.':
            'Exit-Liquidität: wie viele Stück/Tag du realistisch wieder VERKAUFEN kannst (Tagesvolumen ÷ Sell-Konkurrenten+1). Verhindert, dass du auf einem Bestand sitzenbleibst, den der Markt kaum abnimmt. 0 = aus.',
        'Absolute minimum profit per unit (ISK) on recovery – on top of „min exp. profit %“. Kills penny items that look great in percent but yield only a few ISK (the „25 ISK“ trap). 0 = off.':
            'Absoluter Mindest-Gewinn pro Stück (ISK) bei Erholung – zusätzlich zu „Min erw. Gewinn %“. Killt Cent-Items, die prozentual toll aussehen, aber nur ein paar ISK Gewinn bringen (die „25-ISK“-Falle). 0 = aus.',
        'Recovery quality (0–100): rising/stabilised = high (green), still falling = low (red). Already part of the ranking.':
            'Erholungs-Qualität (0–100): steigend/stabilisiert = hoch (grün), noch fallend = niedrig (rot). Fließt bereits ins Ranking ein.',
        'Capital efficiency: competition-adjusted profit/day per ISK tied up, in % per day. Two deals with the same profit/day are not equally good – the one tying up less ISK makes your capital work harder. High = ideal when capital is tight.':
            'Kapitaleffizienz: wettbewerbsbereinigter Gewinn/Tag pro gebundenem ISK, in % pro Tag. Zwei Deals mit gleichem Gewinn/Tag sind nicht gleich gut – der, der weniger ISK bindet, lässt dein Kapital härter arbeiten. Hoch = ideal bei knappem Kapital.',
        'Current price against the historical normal price (median). Small/negative = cheaper, a low entry (good). Strongly positive = the price has spiked → riskier buy entry, downgraded in the ranking.':
            'Aktueller Preis gegenüber dem historischen Normalpreis (Median). Klein/negativ = günstiger, tiefer Einstieg (gut). Stark positiv = Preis ist hochgeschossen → riskanter Buy-Einstieg, wird im Ranking abgewertet.',
        # ---- Tooltips: Regional Trading ----
        'Transport cost per m³ charged by your hauling service (jump freight / hauling). Deducted per item as volume × this rate – so you see the REAL profit after transport (profit/unit, margin and profit/m³ all include it). 0 = no deduction.':
            'Transportkosten pro m³, die dein Frachtdienst verlangt (Jump-Freight / Hauling). Wird je Item als Volumen × diese Rate vom Gewinn abgezogen – so siehst du den ECHTEN Gewinn nach Transport (auch Gewinn/Stk, Marge und Gewinn/m³ berücksichtigen ihn). 0 = kein Abzug.',
        'Cargo capacity of your ship/freighter in m³. Shows below what ONE run realistically yields: the tool mentally fills the hold with the best profit/m³ items (limited by demand at the destination) and shows the profit per trip after freight. 0 = no trip limit.':
            'Frachtkapazität deines Schiffs/Frachters in m³. Zeigt unten, was EINE Fuhre realistisch bringt: das Tool füllt den Frachtraum gedanklich mit den besten Gewinn/m³-Items (begrenzt durch die Nachfrage im Ziel) und zeigt den Gewinn pro Trip nach Fracht. 0 = kein Trip-Limit.',
        'Where you buy – the source. The sell price there counts.':
            'Wo du kaufst – Quelle. Es zählt der dortige Sell-Preis.',
        'Where you sell – the destination. The achievable price and the demand are checked here.':
            'Wo du verkaufst – Ziel. Hier wird der erzielbare Preis und die Nachfrage geprüft.',
        'Sell order: you place a sell order at the destination (higher price, broker fee). Immediate: sell straight into buy orders there (lower, no broker fee).':
            'Sell-Order: du stellst im Ziel eine Verkaufs-Order (höherer Preis, Broker Fee). Sofort: Verkauf direkt an Buy-Orders im Ziel (niedriger, keine Broker Fee).',
        'Ready-made filter setting: sets margin, profit, freight efficiency and liquidity in one click. As soon as you change something by hand, it switches to „Custom“. (Source/destination stay your choice.)':
            'Fertige Filter-Einstellung: setzt Marge, Gewinn, Fracht-Effizienz & Liquidität in einem Klick. Sobald du danach etwas von Hand änderst, springt es auf „Eigene Einstellung“. (Quelle/Ziel bleiben deine Wahl.)',
        'Minimum margin in % on the purchase price, after fees.':
            'Mindest-Gewinnspanne in % auf den Kaufpreis, nach Gebühren.',
        'Minimum profit per unit in ISK. Filters out penny items despite high percentages.':
            'Mindest-Gewinn pro Stück in ISK. Filtert Centartikel trotz hoher Prozente raus.',
        'Minimum demand at the destination: the quantity currently requested there by buy orders (a snapshot).':
            'Mindest-Nachfrage im Ziel: Stückzahl, die dort GERADE auf Buy-Orders nachgefragt wird (Momentaufnahme).',
        'Minimum Ø daily volume at the destination: how many units are actually traded there PER DAY (from the market history). The honest test whether the item sells there. 0 = off. EVE only counts sales per REGION, not per station.':
            'Mindest Ø Tagesvolumen im Ziel: wie viele Stück dort tatsächlich PRO TAG gehandelt werden (aus der Markthistorie). Der ehrliche Test, ob das Item sich dort verkauft. 0 = aus. EVE zählt Verkäufe nur je REGION, nicht je Station.',
        # ---- Tooltips: Filter-Feinheiten und Einstellungen ----
        'THE daytrade proof from the in-game price table: per trading day it measures how deep the daily LOW reaches towards the buy order AND how high the daily HIGH reaches towards the sell order - the MINIMUM of both sides counts, averaged over the window. 100 % = both order sides are fully served every day (a perfect flip item, low at the bottom + high at the top). 0 = filter off.':
            'DER Daytrade-Beleg aus der Ingame-Preistabelle: pro Handelstag wird gemessen, wie tief das Tages-LOW zur Buy-Order reicht UND wie hoch das Tages-HIGH zur Sell-Order reicht - gewertet wird das MINIMUM beider Seiten, gemittelt über das Fenster. 100 % = jeden Tag werden BEIDE Order-Seiten voll bedient (perfektes Flip-Item, Low unten + High oben). 0 = Filter aus.',
        'Min tradability (0–100): how reliably the item is traded daily on BOTH sides – i.e. your buy order fills AND you get rid of it again through your sell order. High = ideal for day/hour trading. 60+ is strong, 35+ usable. 0 = off.':
            'Min Handelbarkeit (0–100): wie zuverlässig das Item täglich an BEIDEN Seiten gehandelt wird – d. h. deine Buy-Order wird gefüllt UND du wirst es über deine Sell-Order wieder los. Hoch = ideal fürs Day-/Stunden-Trading. 60+ ist stark, 35+ brauchbar. 0 = aus.',
        'Min buy fill (0–100 %): share of trading days with a real price spread (daily low < daily high). Only on such days is the BUY side served – your buy order fills. If low == high, only the sell side traded and your buy order sits. High = your buy orders fill reliably. 0 = off.':
            'Min Buy-Füllung (0–100 %): Anteil der Handelstage mit echter Preis-spanne (Tages-Tief < Tages-Hoch). Nur an solchen Tagen wird auch die BUY-Seite bedient – deine Kauf-Order füllt sich. Steht Tief == Hoch, wurde nur die Sell-Seite gehandelt und deine Buy-Order bleibt liegen. Hoch = deine Buy-Orders füllen zuverlässig. 0 = aus.',
        'Max % above normal price (0 = off): hides items whose current price is more than X % above the historical normal price (median) – the ones that have just spiked. That way you only buy on a low entry (in addition to the automatic score downgrade).':
            'Max % über Normalpreis (0 = aus): blendet Items aus, deren aktueller Preis mehr als X % über dem historischen Normalpreis (Median) liegt – die also gerade hochgeschossen sind. So kaufst du nur bei tiefem Einstieg (zusätzlich zur automatischen Score-Abwertung).',
        'Max fresh price SPIKE upwards (0 = off): compares the average of the last 3 trading days with the median before that. If the price is more than X % above it, it has JUST spiked - placing a buy order there is risky, because the price usually falls back and fills exactly then.\nASYMMETRIC: sudden price CRASHES are NOT filtered - buying cheap is the whole point.\nDifference to „max % above normal“: that measures the LEVEL (expensive for weeks), this one the fresh MOVEMENT (jumped yesterday).':
            'Max frischer Preis-SPRUNG nach oben (0 = aus): vergleicht den Schnitt der letzten 3 Handelstage mit dem Median davor. Liegt der Preis mehr als X % darüber, ist er GERADE hochgeschossen - dort eine Buy-Order zu setzen ist riskant, weil der Preis meist zurückfällt und ausgerechnet dann füllt.\nASYMMETRISCH: plötzliche Preis-STÜRZE werden NICHT gefiltert - billig einkaufen ist ja der Sinn der Sache.\nUnterschied zu „Max % über Normal“: das misst das NIVEAU (seit Wochen teuer), das hier die frische BEWEGUNG (gestern gesprungen).',
        'Sales tax EVE deducts on a sale. Included in every profit calculation.':
            'Verkaufssteuer, die EVE beim Verkauf abzieht. Wird in allen Gewinnrechnungen berücksichtigt.',
        'Broker fee in NPC stations when placing an order (reducible by skills/standing, min 1 %). Applies to buy AND sell orders, not to immediate trades.':
            'Broker-Gebühr in NPC-Stationen beim Einstellen einer Order (durch Skills/Standing reduzierbar, min 1 %). Fällt bei Buy- UND Sell-Orders an, nicht beim Sofort-Handel.',
        'Broker fee in player structures (Upwell): 0.5 % SCC surcharge plus the percentage set by the owner. NOT reducible by skills. Used in regional trading when the destination is a structure.':
            'Broker-Gebühr in Spieler-Strukturen (Upwell): 0,5 % SCC-Surcharge + der vom Besitzer gesetzte Prozentsatz. NICHT durch Skills reduzierbar. Wird im Region-Trading verwendet, wenn das Ziel eine Struktur ist.',
        'Which hub price counts as the sale: sell order (higher, with broker fee) or immediate to a buy order (lower, without).':
            'Welcher Jita-Preis als Verkauf gilt: Sell-Order (höher, mit Broker Fee) oder Sofort an Buy-Order (niedriger, ohne).',
        'On: player structures (Keepstars) can be used in regional trading. Needs structure scopes + re-linking.':
            'An: Spielerstrukturen (Keepstars) im Region-Trading nutzbar. Braucht Struktur-Scopes + Neu-Verknüpfen.',
        'On: the „open“ button opens the item in game. Needs the ui scope + re-linking + a logged-in character.':
            'An: „Öffnen“-Knopf öffnet das Item im Spiel. Braucht ui-Scope + Neu-Verknüpfen + eingeloggten Charakter.',
        "Tech level. LP/faction items are excluded on principle because their BPC cost (LP + ISK) cannot be calculated reliably.":
            "Tech-Stufe. LP-/Faction-Items werden grunds\u00e4tzlich ausgeschlossen, weil ihre BPC-Kosten (LP + ISK) nicht verl\u00e4sslich berechenbar sind.",
        # ---- Tooltips: Bauplan-Fenster ----
        'Time efficiency of the FINAL product only – for the build time.':
            'Zeit-Effizienz NUR des Endprodukts – für die Bauzeit.',
        'Which quantity pays off most? Shows the profit curve over quantity, including market depth on the sell side.':
            'Wie viel Menge lohnt sich am meisten? Zeigt Gewinn-Kurve über die Menge, inkl. Markttiefe beim Verkauf.',
        'Replaces the flat price of the shopping list with real sell order book prices – shows how expensive thin markets really are (one live request per material).':
            'Ersetzt den Flachpreis der Einkaufsliste durch echte Sell-Orderbuch-Preise – zeigt, wie teuer dünne Märkte wirklich sind (ein Live-Abruf pro Material).',
        'Less frequently used actions: load ESI data, quantity optimiser, order-book-accurate prices – and for frozen plans „reset frozen stock“.':
            'Seltener gebrauchte Aktionen: ESI-Daten laden, Mengen-Optimierer, orderbuch-genaue Preise – und bei eingefrorenen Plänen „Einfrier-Bestand neu setzen“.',
        'Fetches across all linked characters which original blueprints (BPO) you own and how many.':
            'Holt über alle verknüpften Charaktere, welche Original-Blueprints (BPO) du besitzt und wie viele.',
        'ISK per m³ of transport volume – e.g. the price of your hauling service.\nMultiplied by the total volume of the shopping list.':
            'ISK je m³ Transportvolumen – z.B. der Preis deines Frachtdienstes.\nWird mit dem Gesamtvolumen der Einkaufsliste multipliziert.',
        'A freely entered amount deducted from the profit – e.g. purchased BPCs, brokerage, corp dues.\nApplies to the WHOLE build plan, not per unit.':
            'Frei eingebbarer Betrag, der vom Gewinn abgezogen wird – z.B. gekaufte BPCs, Vermittlungsgebühren, Corp-Abgaben.\nGilt für den GESAMTEN Bauplan, nicht je Stück.',
        'Profit in relation to the total cost (build cost + transport).\nPositive = you earn, negative = you are paying in.':
            'Gewinn im Verhältnis zu den Gesamtkosten (Baukosten + Transport).\nPositiv = du verdienst, negativ = du legst drauf.',
        'No breakdown available – the plan was calculated without ESI adjusted prices (flat rate instead of the EIV formula).':
            'Keine Aufschlüsselung verfügbar – der Plan wurde ohne ESI-Adjusted-Preise gerechnet (Pauschale statt EIV-Formel).',
        # ---- Tooltips: Mengen-Optimierer ----
        'The buy and sell hub is chosen at the top left of the tool and applies to all tabs.':
            'Einkaufs- und Verkaufs-Hub wird oben links im Tool gewählt und gilt für alle Reiter.',
        'Your actual sell price per unit – FIXED, independent of quantity (you sell at your own price, no price decay on selling is assumed). Pre-filled with the sell/unit price from the build plan dialog, editable here. It only determines where the curve stops automatically (at the loss point) – the recommended build quantity does not depend on it.':
            'Dein tatsächlicher Verkaufspreis pro Stück – FEST, unabhängig von der Menge (du verkaufst zu deinem eigenen Preis, kein Preisverfall beim Verkauf angenommen). Vorbelegt mit dem Sell/Stk-Preis aus dem Bauplan-Dialog, hier änderbar. Bestimmt nur, wo die Kurve automatisch aufhört (am Verlustpunkt) – die Baumengen-Empfehlung selbst hängt nicht davon ab.',
        'Cargo space PER TRIP for the SHOPPING LIST (build materials) – NOT for the finished ships/items, which are completed at the build location. 0 = freight trips are not calculated.':
            'Frachtraum PRO FAHRT für die EINKAUFSLISTE (Baumaterialien) – NICHT für die fertigen Schiffe/Items, die werden ja am Bauort fertig. 0 = Frachtfahrten werden nicht berechnet.',
        'The hub is chosen at the top left of the tool and applies to all tabs.':
            'Hub wird oben links im Tool gewählt und gilt für alle Reiter.',
        # ---- Auswahl-Eintraege, Werkzeugleisten, Order-Tiefe, Regional ----
        'Recommended · best all-round flips':
            'Empfohlen · beste Allround-Flips',
        'Active at the PC · many quick flips':
            'Aktiv am PC · viele schnelle Flips',
        'Little time · place orders, check rarely':
            'Wenig Zeit · Order hinlegen, selten nachschauen',
        'Hidden gems · off the beaten track':
            'Geheimtipps · abseits der Masse',
        'Lots of capital · few large trades':
            'Viel Kapital · wenige große Trades',
        'Below Ø (return to the mean)':
            'Unter Ø (Rückkehr zum Schnitt)',
        'Price crash (wait for recovery)':
            'Preis-Crash (Erholung abwarten)',
        'Below build cost (cheaper than production)':
            'Unter Baupreis (billiger als Produktion)',
        'Sell via sell order':
            'Verkauf per Sell-Order',
        'Immediate to buy order':
            'Sofort an Buy-Order',
        'Load deals':
            'Deals laden',
        'Gold search':
            'Gold-Suche',
        '→ Shopping list':
            '→ Einkaufswagen',
        'Price':
            'Preis',
        'Cumulative':
            'Kumuliert',
        'Cost':
            'Kosten',
        'Ø up to here':
            'Ø bis hier',
        'worth it':
            'lohnt',
        'CONTAINER':
            'CONTAINER',
        'Hide all containers':
            'Alle Container ausblenden',
        'Buy in':
            'Kaufen in',
        'Sell in':
            'Verkaufen in',
        'Sale type':
            'Verkaufs-Art',
        # ---- Ladebildschirm und Unterreiter ----
        '◈ TRADING TIP':
            '◈ TRADING-TIPP',
        'Cancel':
            'Abbrechen',
        'Refreshing portfolio + prices …':
            'Aktualisiere Portfolio + Preise …',
        'Computing deals …':
            'Berechne Deals …',
        'Gold search …':
            'Gold-Suche …',
        'Searching for missing blueprints …':
            'Suche fehlende Blueprints …',
        'Searching contracts …':
            'Contracts durchsuchen …',
        'Searching swing candidates …':
            'Suche Swing-Kandidaten …',
        'Calculating the floor …':
            'Rechne Boden auf …',
        'Searching your structures …':
            'Suche deine Strukturen …',
        'Searching regional arbitrage …':
            'Suche Regional-Arbitrage …',
        'Sell list':
            'Verkaufsliste',
        'Load prices':
            'Preise laden',
        'Copy prices → in game':
            'Preise → Ingame kopieren',
        'Clear list':
            'Liste leeren',
        'Fill from portfolio':
            'Aus Portfolio füllen',
        'Copy undercut sell':
            'Unterbietende Sell-Preise kopieren',
        # ORDERS JE CHARAKTER (Nutzer-Befund 22.09.2026)
        'Hide active orders':
            'Aktive Orders ausblenden',
        # Order-Leiter (Daytrade/Swing/Regional), 22.09.2026
        'Add to shopping list':
            'In den Einkaufswagen',
        'Quantity:':
            'Menge:',
        'Selected: {name}':
            'Gew\u00e4hlt: {name}',
        'No item selected \u2013 click one in the list.':
            'Kein Item gew\u00e4hlt \u2013 eines in der Liste anklicken.',
        'How many units of the selected item go into the shopping list. Preset with a sensible suggestion \u2013 overwrite it as you like.':
            'Wie viele St\u00fcck des gew\u00e4hlten Items in den Einkaufswagen gehen. Mit einem sinnvollen Vorschlag vorbelegt \u2013 einfach \u00fcberschreiben.',
        "Hides items for which THIS character still has an open buy order in game \u2013 the stack is still being bought up.\nAn order belonging to another of your characters never hides anything: it says nothing about this character's stock.":
            'Blendet Positionen aus, f\u00fcr die DIESER Charakter im Spiel noch eine offene Kauf-Order hat \u2013 der Stack wird also noch aufgekauft.\nDie Order eines anderen deiner Charaktere blendet nie etwas aus: sie sagt \u00fcber den Bestand dieses Charakters nichts.',
        '{n} Item(s)':
            '{n} Item(s)',
        '{n} Item(s) \u2013 {k} hidden (open buy order)':
            '{n} Item(s) \u2013 {k} ausgeblendet (offene Kauf-Order)',
        'Buy order at: {chars}':
            'Kauf-Order bei: {chars}',
        'Sell order at: {chars}':
            'Verkaufs-Order bei: {chars}',
        "Another character of yours \u2013 it says nothing about THIS character's stock, which is why it does not mark this row.":
            'Ein anderer deiner Charaktere \u2013 das sagt \u00fcber den Bestand DIESES Charakters nichts, deshalb markiert es diese Zeile nicht.',
        # Einkaufswagen ohne "In buy order?" (Nutzer 22.09.2026)
        "Only \u201eBuy order\u201c rows in the list (or list empty) \u2013 they do NOT belong in the multibuy. Place a buy order for them instead.":
            "Nur \u201eBuy-Order\u201c-Zeilen in der Liste (oder Liste leer) \u2013 die geh\u00f6ren NICHT in den Multibuy. Stell daf\u00fcr eine Buy-Order.",
        ' ({n} daytrade item(s) in the list, but they do NOT belong in Multibuy – use the card „How much to buy“ for those.)':
            ' ({n} Daytrade-Item(s) in der Liste, die gehören aber NICHT in den Multibuy – nimm dafür die Karte „Wie viel kaufen“.)',
        'Sold':
            'Verkauft',
        'Current sell':
            'Aktueller Sell',
        'Sell price':
            'Verkaufspreis',
        # DER KOPF SAGT DEN MODUS (Nutzer 22.09.2026). Dieselbe Spalte
        # traegt zwei verschiedene Zahlen-Arten - der Kopf nennt sie.
        'Sell price (target)':
            'Verkaufspreis (Ziel-Marge)',
        'Sell price (undercut)':
            'Verkaufspreis (Undercut)',
        'Proceeds (net)':
            'Erlös (netto)',
        'Exp. profit':
            'Erw. Gewinn',
        'All at target price':
            'Alle zum Ziel-Preis',
        'Open':
            'Öffnen',
        'Order update':
            'Order-Update',
        'Check orders':
            'Orders prüfen',
        'Next ▶':
            'Nächste ▶',
        '„Next“ skips orders you repriced less than this long ago. Days only: whole calendar days, the order is due again from 00:01. With hours: exact time since the change (days + hours add up). 0 and 0 = every order every time. The clock of an order starts by itself – with the first „Next“ on it or when you change it in game – and ends when the order no longer exists. A different interval for one item: right-click its row. Applied with Enter or a click elsewhere.':
            '„Nächste“ überspringt Orders, die du vor weniger als dieser Zeit nachgebessert hast. Nur Tage: volle Kalendertage, die Order ist ab 00:01 wieder dran. Mit Stunden: genaue Zeit seit der Änderung (Tage + Stunden werden addiert). 0 und 0 = jede Order bei jedem Durchgang. Die Uhr einer Order startet von selbst – beim ersten „Nächste“ auf sie oder wenn du sie im Spiel änderst – und endet, wenn die Order nicht mehr existiert. Anderes Intervall für ein Item: Rechtsklick auf seine Zeile. Wird mit Enter oder einem Klick woanders übernommen.',
        '⏳ in {left}':
            '⏳ in {left}',
        'Changed on {since} – your interval for this item is {iv}. „Next“ skips this order until {due}, then it is due again; „Price“ still copies the new price.':
            'Geändert am {since} – dein Intervall für dieses Item beträgt {iv}. „Nächste“ überspringt diese Order bis {due}, dann ist sie wieder dran; „Preis“ kopiert den neuen Preis trotzdem.',
        'Pause between repricings for {name} (0 days and 0 hours = every time):':
            'Pause zwischen Nachbesserungen für {name} (0 Tage und 0 Stunden = jedes Mal):',
        'Days:':
            'Tage:',
        'Hours:':
            'Stunden:',
        'Skip if updated within:':
            'Überspringen bei Änderung innerhalb von:',
        'days':
            'Tage',
        'All remaining orders are waiting for their interval':
            'Alle übrigen Orders warten auf ihr Intervall',
        '{n} order(s) need repricing but were changed within the interval – „Next“ skips them.':
            '{n} Order(s) müssten nachgebessert werden, wurden aber innerhalb des Intervalls geändert – „Nächste“ überspringt sie.',
        '⏳ tomorrow':
            '⏳ morgen',
        '⏳ in {n} days':
            '⏳ in {n} Tagen',
        'Interval for this item…':
            'Intervall für dieses Item…',
        'Use the default interval again':
            'Wieder das Standard-Intervall nutzen',
        'Interval for this item':
            'Intervall für dieses Item',
        'Buy orders (outbid?)':
            'Buy-Orders (Überboten?)',
        'Sell orders (undercut?)':
            'Sell-Orders (Unterboten?)',
        'Your order':
            'Deine Order',
        'Best buy':
            'Bester Buy',
        'Best sell':
            'Bester Sell',
        'New price':
            'Neuer Preis',
        'Price history':
            'Kursverlauf',
        'Item:':
            'Item:',
        'Copy multibuy':
            'Multibuy kopieren',
        'Work-through mode':
            'Abarbeiten-Modus',
        'Total cost':
            'Gesamtkosten',
        'Suggested quantity':
            'Vorgeschlagene Menge',
        'Character':
            'Charakter',
        'Action':
            'Aktion',
        'Remove':
            'Entfernen',
        'Link character':
            'Charakter verknüpfen',
        'Link your EVE characters with the official login. Only a refresh token is stored securely – no password.':
            'Verknüpfe deine EVE-Charaktere per offiziellem Login. Es wird nur ein Refresh-Token sicher gespeichert – kein Passwort.',
        # ---- Daytrade-Presets und Gold-Fenster ----
        # NICHT HIER: die Strategienamen (Spanne/Stunden/Konkurrenz/
        # Nische/Kapital) sind DICT-SCHLUESSEL in der Gold-Suche und
        # laufen als Datenwert durch die Logik. Uebersetzt gehoeren
        # sie erst beim ANZEIGEN in der Spalte "Gefunden in" -
        # ein eigener, noch offener Schritt.
        'Recommended · all prices':
            'Empfohlen · alle Preise',
        'Recommended · mid range (300k–20M)':
            'Empfohlen · Mittelklasse (300k–20M)',
        'Recommended · expensive (from 20M)':
            'Empfohlen · teuer (ab 20M)',
        'Active at the PC · mid range':
            'Aktiv am PC · Mittelklasse',
        'Little time · hardly any competition':
            'Wenig Zeit · kaum Konkurrenz',
        'Little time · expensive single items':
            'Wenig Zeit · teure Einzelstücke',
        'Hidden gems · overlooked mid range':
            'Geheimtipps · übersehene Mittelklasse',
        'Lots of capital · efficiently tied up':
            'Viel Kapital · effizient gebunden',
        'Lots of capital · big single trades':
            'Viel Kapital · dicke Einzeltrades',
        'Gold search – the best flip chances':
            'Gold-Suche – die besten Flip-Chancen',
        'Capital you want to use:':
            'Kapital, das du einsetzen willst:',
        'Rank':
            'Rang',
        'Price (sell)':
            'Preis (Sell)',
        'Found in':
            'Gefunden in',
        'Gold score':
            'Gold-Score',
        'Selection → shopping list':
            'Auswahl → Einkaufswagen',
        # ---- Handelsplan ----
        'Capital':
            'Kapital',
        'Action':
            'Aktion',
        'Buy':
            'Kaufen',
        "Buy": "Kaufen",
        "Buy price": "Kaufpreis",
        # ---- Restliche Anzeigetexte (Sitzung 12, letzte Runde) ----
        'Loading …':
            'Lädt …',
        'Hide downtrends':
            'Abwärtstrends ausblenden',
        'Checking …':
            'Prüfe …',
        '＋ Add structure …':
            '＋ Struktur hinzufügen …',
        'Open':
            'Öffnen',
        'MY BUILD PLANS':
            'MEINE BAUPLÄNE',
        'Not loaded yet – press „↻ Load blueprints“.':
            'Noch nicht geladen – „↻ Blueprints laden“ drücken.',
        'Add structure':
            'Struktur hinzufügen',
        'Right-click a structure here to remove it from the list.':
            'Rechtsklick auf eine Struktur hier entfernt sie aus der Liste.',
        'Remove \u201e{name}\u201c from the list':
            '\u201e{name}\u201c aus der Liste entfernen',
        'Remove structure':
            'Struktur entfernen',
        'Remove \u201e{name}\u201c from the hub list? Your orders and data there stay; you can add it again any time.':
            '\u201e{name}\u201c aus der Hub-Liste entfernen? Deine Orders und Daten dort bleiben; du kannst sie jederzeit wieder hinzufügen.',
        'Structure removed from the hub list.':
            'Struktur aus der Hub-Liste entfernt.',
        'Open build plan':
            'Bauplan öffnen',
        'Open price history':
            'Kursverlauf öffnen',
        'Checking structure access …':
            'Prüfe Struktur-Zugang …',
        'Loading order books …':
            'Lade Orderbücher …',
        'Add':
            'Hinzufügen',
        'Expected proceeds (net)':
            'Erwarteter Erlös (netto)',
        'Buy order suggestion – select an item in the list':
            'Buy-Order-Vorschlag – Item in der Liste wählen',
        'Apply as quantity':
            'Als Menge übernehmen',
        'Hide temporarily':
            'Vorübergehend ausblenden',
        'Fees actual (journal)':
            'Gebühren echt (Journal)',
        'Buys only':
            'Nur Käufe',
        'Sales only':
            'Nur Verkäufe',
        'On (open market in game)':
            'An (Markt ingame öffnen)',
        '⬇ Check for a new program version':
            '⬇ Auf neue Programm-Version prüfen',
        'Fees from skills (EVE-exact, NPC station)':
            'Gebühren aus Skills (EVE-genau, NPC-Station)',
        'Storage & cleanup':
            'Speicher & Aufräumen',
        '↻ Refresh size':
            '↻ Größe aktualisieren',
        'Delete old transactions':
            'Alte Transaktionen löschen',
        'No build plans saved yet. Open a build plan and click „Save build plan“.':
            'Noch keine gespeicherten Baupläne. Öffne einen Bauplan und klicke „Bauplan speichern“.',
        "\u2713 linked":
            "\u2713 verkn\u00fcpft",
        "nothing there yet":
            "noch nichts dort",
        "not linked yet":
            "noch nicht verkn\u00fcpft",
        "nothing linked yet":
            "noch nichts verkn\u00fcpft",
        'No structures yet. Add your first one.':
            'Noch keine Strukturen. Füge deine erste hinzu.',
        'WHICH STRUCTURE FOR WHICH ACTIVITY?':
            'WELCHE STRUKTUR FÜR WELCHE AKTIVITÄT?',
        'Please choose source and destination above.':
            'Bitte oben Quelle und Ziel wählen.',
        'No order data available for this item.':
            'Für dieses Item liegen keine Order-Daten vor.',
        'Nothing pasted.':
            'Nichts eingefügt.',
        'Fee source':
            'Gebühren-Quelle',
        'Transactions older than:':
            'Transaktionen älter als:',
        'Check recipes':
            'Rezepte prüfen',
        'No character linked':
            'Kein Charakter verknüpft',
        'No EVE character is linked yet.':
            'Es ist noch kein EVE-Charakter verknüpft.',
        'No linked characters.':
            'Keine verknüpften Charaktere.',
        'For „below build cost“ load the blueprints first.':
            'Für „Unter Baupreis“ zuerst „SDE laden“.',
        'Searching hold candidates (loading price histories) …':
            'Suche Halten-Kandidaten (lade Preisverläufe) …',
        # ---- Letzte Anzeigetexte (Sitzung 12) ----
        "Searching public contracts across New Eden \u2026 (takes a few minutes)":
            "Suche \u00f6ffentliche Contracts in ganz New Eden \u2026 (dauert ein paar Minuten)",
        "Want to sell everything in your in-game hangar quickly?\n\n1. In game: select all items in the hangar, Ctrl+C.\n2. Paste them in here, Ctrl+V.\n3. Press \u201eCopy undercut sell\u201c: every item gets a price just below the cheapest sell order at your hub.\n4. In EVE's sell window: \u201eImport prices from clipboard (Decimal Point)\u201c.":
            "Willst du alles aus deinem Hangar im Spiel schnell verkaufen?\n\n1. Im Spiel: alle Items im Hangar markieren, Strg+C.\n2. Hier einf\u00fcgen, Strg+V.\n3. \u201eUnterbietende Sell-Preise kopieren\u201c dr\u00fccken: jedes Item bekommt einen Preis knapp unter der billigsten Sell-Order an deinem Hub.\n4. Im Verkaufsfenster von EVE: \u201eImport prices from clipboard (Decimal Point)\u201c.",
        'No system selected – search for a build system above (e.g. „Jita“) for the live cost index.':
            'Kein System gewählt – oben ein Bau-System suchen (z. B. „Jita“) für den Live-Kosten-Index.',
        'Load the blueprints first (that also loads the category/tech data).':
            'Erst „SDE laden“ (lädt auch die Kategorie-/Tech-Daten).',
        'Please press „Market scan“ at the top first (for material prices).':
            'Bitte zuerst oben „Markt-Scan“ drücken (für Materialpreise).',
        'No daily volume known – click „Load prices“ (loads order depth and daily volume). Without history I cannot suggest an order size.':
            'Kein Tagesvolumen bekannt – auf „Preise laden“ klicken (lädt Order-Tiefe und Tagesvolumen). Ohne Historie kann ich keine Ordergröße vorschlagen.',
        'No character linked – please log in under „Characters“ first.':
            'Kein Charakter verknüpft – bitte zuerst unter „Charaktere“ einloggen.',
        'Assumed: you own the blueprint (unlimited) – no invention needed for this item.':
            'Angenommen: eigene Blaupause vorhanden (unbegrenzt) - keine Invention nötig für dieses Item.',
        'ESI data active – the run planner uses it directly for scheduling.':
            'ESI-Daten aktiv - der Runplaner nutzt sie direkt für die Zeitplanung.',
        'No characters linked – add them in the Characters tab.':
            'Keine Charaktere verknüpft – im Charaktere-Tab hinzufügen.',
        'Items without your own blueprint are assumed to be unlimited (you buy or copy them).':
            'Items ohne eigene Blaupause werden als unbegrenzt verfügbar angenommen (kaufst/kopierst sie eben).',
        'No character linked – link one under „Characters“, then real blueprints load automatically.':
            'Kein Charakter verknüpft - unter "Charaktere" verknüpfen, dann werden echte Blaupausen automatisch geladen.',
        'not estimable':
            'nicht schätzbar',
        'Could not read skills/standings for any character – the scope may be missing, link again once.':
            'Konnte bei keinem Charakter Skills/Standings lesen - Scope fehlt evtl., einmal neu verknüpfen.',
        'All blueprints your linked characters own (via ESI, wherever they are).':
            'Alle Blueprints, die deine verknüpften Charaktere besitzen (per ESI, egal wo sie liegen).',
        'Merged from „below Ø“ and „price crash“. Rated by discount depth × expected recovery profit × safety × resaleability.':
            'Zusammengeführt aus „unter Ø“ + „Preis-Crash“. Bewertet nach Rabatt-Tiefe × Erwartetem Erholungs-Gewinn × Sicherheit × Wiederverkaufbarkeit.',
        "Units": "Stück",
        "Surplus": "Überschuss",
        "Paste here if ESI is not fast enough.":
            "Einfügen, falls ESI nicht schnell genug ist.",
        "No characters / client ID linked.": "Keine Charaktere/Client-ID verknüpft.",
        # ---- Nutzer-Screenshots Sitzung 12: Container, Zeitfenster, Presets ----
        'Trade / container':
            'Handeln / Container',
        'Qty':
            'Menge',
        'Hub value':
            'Jita-Wert',
        '{n} days':
            '{n} Tage',
        '1 year':
            '1 Jahr',
        'Max':
            'Max',
        '{hub}: {n} items captured. „Load deals“.':
            '{hub}: {n} Items erfasst. „Deals laden“.',
        'Min margin':
            'Min Marge',
        'Min profit/unit (ISK)':
            'Min Gewinn/Stk (ISK)',
        'Min demand (buy now)':
            'Min Nachfrage (Buy jetzt)',
        'Min Ø daily volume destination':
            'Min Ø Tagesvolumen Ziel',
        'Min profit/m³ (ISK)':
            'Min Gewinn/m³ (ISK)',
        'Price from':
            'Preis ab',
        'Price to (0=∞)':
            'Preis bis (0=∞)',
        'Sell (destination)':
            'Verkauf (Ziel)',
        'Profit/m³':
            'Gewinn/m³',
        'm³/unit':
            'm³/Stk',
        'Demand destination':
            'Nachfrage Ziel',
        'Supply destination':
            'Angebot Ziel',
        'Ø daily vol destination':
            'Ø Tagesvol Ziel',
        'Small safe dips · quick recovery':
            'Kleine sichere Dips · schnelle Erholung',
        'Deep dips · patience & a thick cushion':
            'Tiefe Dips · Geduld & dickes Polster',
        'Collect bulk goods · high volume':
            'Massenware einsammeln · hohes Volumen',
        'Safe exit · easy to resell':
            'Sicherer Exit · leicht wieder verkaufbar',
        'Balanced · solid 8 %+':
            'Ausgewogen · solide 8 %+',
        'Expensive chunks · capital & fat margin':
            'Teure Brocken · Kapital & dicke Marge',
        'Safe margin (liquid destinations)':
            'Sichere Marge (liquide Ziele)',
        'Freight-efficient (profit/m³)':
            'Fracht-effizient (Gewinn/m³)',
        'Cheap bulk (high volume)':
            'Billig-Bulk (hohes Volumen)',
        'Expensive niche (fat margin)':
            'Teure Nische (dicke Marge)',
        "{n} items captured in {hub}. Now „Load deals“.":
            "{n} Items in {hub} erfasst. Jetzt „Deals laden“.",
        "{hub}: {n} items captured. „Load SDE“ (once), then „Find blueprints“.":
            "{hub}: {n} Items erfasst. „SDE laden“ (einmalig), dann „Blaupausen suchen“.",
        "„Load deals“.": "„Deals laden“.",
        "„Load SDE“, then „Find blueprints“.":
            "„SDE laden“, dann „Blaupausen suchen“.",
        '\u26a0 No market scan yet \u2013 run it once.':
            '\u26a0 Noch kein Markt-Scan \u2013 einmal ausf\u00fchren.',
        # ---- Zielzeit je Stufe im Runplaner (24.09.2026) ----
        '{d} d {h} h': '{d} T {h} h',
        '(building {n}/{m} runs)': '(im Bau {n}/{m} Runs)',
        # ---- Plan-Farben (23.09.2026) ----
        'Colour of this build plan \u2013 click to choose.':
            'Farbe dieses Bauplans \u2013 zum Ausw\u00e4hlen klicken.',
        'No colour': 'Keine Farbe',
        # ---- Multi-Bauplan: Karte einklappen (23.09.2026) ----
        'Hide the end products of this bundle':
            'Endprodukte dieses B\u00fcndels einklappen',
        'Show the end products of this bundle':
            'Endprodukte dieses B\u00fcndels ausklappen',
        # ---- Kopfzeile (23.09.2026) ----
        'Structure: add an Upwell structure as a trading place (needs a linked character with market/docking access and the structure scope) - or any NPC station. How to copy it: dock there in game, right-click the structure/station name and choose \u201eCopy Info\u201c, then paste it here. Selectable in the dropdown afterwards.':
            'Struktur: eine Upwell-Struktur als Handelsplatz hinzuf\u00fcgen (braucht einen verkn\u00fcpften Charakter mit Markt-/Andockrecht und den Struktur-Scope) - oder jede NPC-Station. So kopierst du sie: ingame dort andocken, Rechtsklick auf den Struktur-/Stationsnamen, \u201eCopy Info\u201c w\u00e4hlen und hier einf\u00fcgen. Danach im Dropdown w\u00e4hlbar.',
        # ---- Handels-Reiter: rechte Leiste (23.09.2026) ----
        # Zwei Gruppen wie in der Bau-Rail: erst suchen, dann in den Wagen.
        # ---- Industrie-Reiter: rechte Leiste und Plan-Karten ----
        'PLANNING':
            'PLANEN',
        'Scanner':
            'Scanner',
        'My blueprints':
            'Meine Blueprints',
        'PRODUCTION':
            'PRODUKTION',
        'New build plan':
            'Neuer Bauplan',
        'My build plans':
            'Meine Baupläne',
        # emm490: eigener Uebertitel fuer die beiden Ist-Zustand-Seiten
        # (Industry jobs, Stock locations) - sie planen nichts.
        'OVERVIEW':
            'ÜBERSICHT',
        'SETUP':
            'SETUP',
        'Structures':
            'Strukturen',
        "Done":
            "Fertig",
        'Mark the plan as COMPLETED by hand – e.g. when the invention did not cover every unit and the ESI check therefore never reaches the full quantity.\nAn existing material reservation is RELEASED: the material is used up, other plans should no longer see it as blocked.':
            'Plan von Hand als ABGESCHLOSSEN markieren – z.B. wenn die Invention nicht für alle Stück gereicht hat und der ESI-Check deshalb nie auf die volle Menge kommt.\nEine bestehende Material-Reservierung wird dabei FREIGEGEBEN: das Material ist verbaut, andere Pläne sollen es nicht länger als blockiert sehen.',
        'Profit ≈ {isk} ISK':
            'Gewinn ≈ {isk} ISK',
        '✅ Completed':
            '✅ Abgeschlossen',
        'Build {cost}/unit':
            'Bau {cost}/Stk',
        "Sell {sell}": "Verkauf {sell}",
        "Recommended sale per unit: {sell}\nClick copies it to the clipboard "
        "\u2013 paste it into the price field of the sell order in game.":
            "Empfohlener Verkauf pro St\u00fcck: {sell}\nKlick kopiert ihn in die "
            "Zwischenablage \u2013 ins Preisfeld der Verkaufsorder im Spiel "
            "einf\u00fcgen.",
        "In bundle: build {cost}/unit": "Im B\u00fcndel: Bau {cost}/Stk",
        "Built through multi build plan \u201e{multi}\u201c. Build cost per unit "
        "is this product's share of the bundle (shared intermediates split by "
        "demand): {cost}. The sell price reaches your target margin after fees; "
        "the profit is sale at the last market scan minus fees minus that share.":
            "Wird \u00fcber den Multi-Bauplan \u201e{multi}\u201c gebaut. Die Baukosten "
            "je St\u00fcck sind der Anteil dieses Produkts am B\u00fcndel (geteilte "
            "Zwischenprodukte nach Bedarf aufgeteilt): {cost}. Der Verkaufspreis "
            "erreicht nach Geb\u00fchren deine Ziel-Marge; der Gewinn ist Verkauf zum "
            "letzten Markt-Scan minus Geb\u00fchren minus dieser Anteil.",
        "Built through multi build plan \u201e{multi}\u201c. Build cost per unit "
        "is this product's share of the bundle (shared intermediates split by "
        "demand); the profit is sale at the last market scan minus fees minus "
        "that share \u2013 all end products add up to the bundle's total profit.":
            "Wird \u00fcber den Multi-Bauplan \u201e{multi}\u201c gebaut. Die Baukosten "
            "je St\u00fcck sind der Anteil dieses Produkts am B\u00fcndel (geteilte "
            "Zwischenprodukte nach Bedarf aufgeteilt); der Gewinn ist Verkauf zum "
            "letzten Markt-Scan minus Geb\u00fchren minus dieser Anteil \u2013 alle "
            "Endprodukte zusammen ergeben den Gesamtgewinn des B\u00fcndels.",
        "End product of multi build plan {name}":
            "Endprodukt des Multi-Bauplans {name}",
        "Sell/unit at last scan: {sell}":
            "Verkauf/Stk zum letzten Scan: {sell}",
        "Built through the multi build plan: its shopping list contains this "
        "product, shared intermediates are counted once. Build cost per unit "
        "is this product's share of the bundle; profit per end product adds "
        "up to the bundle's total profit.":
            "Wird \u00fcber den Multi-Bauplan gebaut: seine Einkaufsliste enth\u00e4lt "
            "dieses Produkt, geteilte Zwischenprodukte z\u00e4hlen einmal. Die "
            "Baukosten je St\u00fcck sind der Anteil dieses Produkts am B\u00fcndel; "
            "der Gewinn je Endprodukt summiert sich zum Gesamtgewinn des B\u00fcndels.",
        'Build price per unit: {cost}\nRecommended sale per unit: {sell}':
            'Baupreis pro Stück: {cost}\nEmpfohlener Verkauf pro Stück: {sell}',
        # ---- Tooltips: Bauplan-Reiter ----
        'Hides the normal result list and fine filters and shows ONLY the capital ships (carrier/dreadnought/FAX/titan/supercarrier/freighter) filling the window – since capitals have no market price, they need different filters anyway. Right-click a ship to open its build plan directly.':
            'Blendet die normale Ergebnisliste + Feinfilter aus und zeigt NUR die Capital-Schiffe (Carrier/Dreadnought/FAX/Titan/Supercarrier/Freighter) füllend im Fenster - da Capitals keinen Marktpreis haben, brauchen sie sowieso andere Filter als der Rest. Rechtsklick auf ein Schiff öffnet direkt den Bauplan.',
        'Decryptor for invention (changes success chance and runs → invention cost per unit).':
            'Decryptor für Invention (ändert Erfolgschance & Runs → Invention-Kosten pro Stück).',
        'Recomputes the exact build-plan maths for EVERY result below (batch size and rounding effects, real job costs) instead of the quick per-unit estimate – quantity = Ø daily volume (a realistic build and sell size). Takes a few seconds to a minute depending on the number of hits. Results are kept for this session only (RAM, no file) – no data litter on the disk.':
            'Rechnet für JEDES Ergebnis unten die genaue Bauplan-Rechnung nach (Losgrößen-/Rundungseffekte, echte Job-Kosten) statt der schnellen Pro-Stück-Schätzung - Menge = Ø Tagesvolumen (realistische Bau-/Verkaufsgröße). Dauert je nach Trefferzahl ein paar Sekunden bis eine Minute. Ergebnisse werden nur für diese Sitzung gemerkt (RAM, keine Datei) - kein Datenmüll auf der Platte.',
        'Searches public contracts in ALL regions for capital sales and derives a reference value per ship type. Capitals are sold everywhere, not only in the hub – a scan over a single region yields no price at all for many types, or just one.\nTAKES LONGER (all of New Eden instead of one region, several minutes depending on time of day).\nThe MEDIAN is shown (the middle price): contract prices regularly have outliers on the high side that would skew an average. The average is in the tooltip of the cell next to it.\nPublic offers only – ESI sees alliance-internal contracts only through a character with the director or accountant role in that corp, which this scan does not cover.':
            'Durchsucht öffentliche Contracts in ALLEN Regionen nach Capital-Verkäufen und bildet daraus einen Richtwert je Schiffstyp. Capitals werden überall verkauft, nicht nur im Hub - ein Scan über nur eine Region liefert für viele Typen gar keinen oder nur einen einzigen Preis.\nDAUERT LÄNGER (ganz New Eden statt einer Region, je nach Tageszeit mehrere Minuten).\nAngezeigt wird der MEDIAN (der mittlere Preis): Contract-Preise haben regelmäßig Ausreißer nach oben, die einen Mittelwert verziehen würden. Der Mittelwert steht im Tooltip der Zelle daneben.\nNur öffentliche Angebote - Allianz-interne Contracts sieht ESI nur über einen Charakter mit Director/Accountant-Rolle in der jeweiligen Corp, das deckt dieser Scan nicht ab.',
        # ---- Tooltips: Bauplan-Fenster ----
        'On: ME/TE are freely editable here and the invention maths above in this panel is ignored for this end product (no invention cost) – e.g. when you already own the BPC or want to buy it instead of inventing it.':
            'An: ME/TE hier frei editierbar, die Invention-Rechnung oben in diesem Panel wird für dieses Endprodukt ignoriert (keine Invention-Kosten) - z.B. wenn du die BPC schon besitzt oder kaufen willst, statt sie zu erfinden.',
        'How many runs does ONE of your own BPCs have (not a BPO – a blueprint copy runs out eventually)? From that the tool works out how many BPC copies you need for the quantity set above – otherwise the run planner cannot split the end product across build slots and characters.':
            'Wie viele Runs hat EINE deiner eigenen BPCs (nicht BPO - eine Blueprint-Kopie ist irgendwann aufgebraucht)? Daraus errechnet das Tool automatisch, wie viele BPC-Kopien du für die oben eingestellte Menge brauchst - sonst weiß der Runplaner nicht, wie er das Endprodukt auf Bau-Slots/Charaktere aufteilen soll.',
        'ON: freezes the PLAN – recipe structure, buy/build decisions, quantities and run planner are fixed from now on (along with purchase prices, the job cost basis and the PURCHASING stock as of NOW). That way you can work on the run planner for days without it recalculating behind your back. PROGRESS is ticked off automatically from your ESI jobs (runs delivered since freezing), and ONLY the sell price of the end product stays live – so weeks later you still see the real profit against the purchase costs OF THAT TIME.\nOFF: back to live prices, live stock and a live plan.':
            'AN: friert den PLAN ein - Rezept-Struktur, Kauf/Bau-Entscheidungen, Mengen und Runplaner stehen ab jetzt fest (dazu Einkaufspreise, Jobkosten-Basis und der EINKAUFS-Bestand vom Stand JETZT). Am Runplaner kann man damit tagelang arbeiten, ohne dass er sich unter der Hand neu rechnet. Der FORTSCHRITT wird aus deinen ESI-Jobs automatisch abgehakt (gelieferte Runs seit dem Einfrieren), und NUR der Verkaufspreis des Endprodukts bleibt live - so sieht man in Wochen noch den echten Gewinn gegen die DAMALIGEN Einkaufskosten.\nAUS: zurück zu Live-Preisen, Live-Bestand und Live-Plan.',
        'Sets ONLY the frozen STOCK to the current live state (within the chosen stock scope) – prices and the job cost basis stay from the day of freezing. This clears out remote storage from the frozen state that the new build-structure scope no longer counts.\nSave the build plan afterwards so it survives a restart.':
            'Setzt NUR den eingefrorenen BESTAND auf den aktuellen Live-Stand (im gewählten Bestands-Scope) - Preise und Jobkosten-Basis bleiben vom Einfrier-Tag. Räumt z.B. Fern-Lager aus dem Einfrier-Stand, die der neue Scope nicht mehr zählt.\nDanach „Bauplan speichern“, damit es den Neustart überlebt.',
        'One click instead of four: fetches your real blueprints (BPOs/BPCs) for the end product, components and reactions AND reduces the invention attempts needed – all at once, instead of hunting for the individual buttons in each tab.':
            'Ein Klick statt vier: holt deine echten Blaupausen (BPOs/BPCs) für Endprodukt, Komponenten, Reaktionen UND reduziert die nötigen Invention-Versuche - alles auf einmal, statt die einzelnen Knöpfe in jedem Tab einzeln zu suchen.',
        'The buy and sell hub is chosen at the top left of the tool and applies to all tabs. The structure icon marks your market structures. With \u201eLoad order-book prices into the plan\u201c (Tools) its real sell order book is used for the material costs.':
            'Einkaufs-/Verkaufs-Hub wird oben links im Tool gewählt und gilt für alle Reiter. Das Struktur-Symbol markiert deine Markt-Strukturen. Mit \u201eOrderbuch-Preise in den Plan laden\u201c (Werkzeuge) wird dessen echtes Sell-Order-Buch für die Materialkosten genutzt.',
        'WHERE do you sell the end product? That changes two things:\n• the BROKER FEE (depends on your standings towards the station owner – different per hub)\n• the SELL PRICE (looked up there for this one item, no full market scan needed)\nPURCHASING stays at the scanned hub – you buy where the market scan comes from.\nIn player structures the owner sets the broker fee themselves; ESI does not report it – the global value applies there.':
            'WO verkaufst du das Endprodukt? Das ändert zwei Dinge:\n• die BROKER FEE (hängt an deinen Standings zum Stationsbesitzer – je Hub verschieden)\n• den VERKAUFSPREIS (wird für dieses eine Item dort abgefragt, kein kompletter Markt-Scan nötig)\nDer EINKAUF bleibt am gescannten Hub – gekauft wird dort, wo der Markt-Scan herkommt.\nBei Spielerstrukturen setzt der Besitzer die Broker Fee selbst; ESI liefert sie nicht – dort gilt der globale Wert.',
        'Builds everything that the manufacturing depth allows – EVEN when buying would be cheaper.\n\nDifference to the manufacturing depth: that decides WHICH categories you build yourself at all. This checkbox additionally switches off the cost comparison that otherwise decides per item.':
            'Baut alles, was laut Fertigungstiefe baubar ist – AUCH wenn Kaufen günstiger wäre.\n\nUnterschied zur Fertigungstiefe: die sagt, WELCHE Kategorien du überhaupt selbst baust. Dieser Haken schaltet zusätzlich die Kostenrechnung ab, die sonst pro Item entscheidet.',
        '„Last change detected“ is NOT the same as „last checked“.\nESI answers regularly even when nothing has happened in your storage –\nso the program compares the stock itself and shows the moment when it\nwas last actually different.':
            '„Letzte festgestellte Änderung“ ist NICHT dasselbe wie „zuletzt geprüft“.\nESI antwortet regelmäßig, auch wenn sich an deinem Lager nichts getan hat -\ndeshalb vergleicht das Programm den Bestand selbst und zeigt hier den\nZeitpunkt, an dem er zuletzt wirklich anders war.',
        'Opens a window with what this plan still has to buy. There you copy the list for Multibuy or go to the Shopping list.':
            'Öffnet ein Fenster mit allem, was dieser Plan noch kaufen muss. Dort kopierst du die Liste für Multibuy oder gehst zum Einkaufswagen.',
        'ESI caches assets for up to an hour. Freshly delivered or just relocated material is therefore still missing there.\nThe same goes for material in places ESI cannot see for you.\nWhat you paste here applies as long as it is NEWER than the ESI data – after that ESI takes over again automatically.':
            'ESI cacht Assets bis zu einer Stunde. Frisch abgeliefertes oder gerade umgelagertes Material fehlt dort also noch.\nEbenso Material an Orten, die ESI für dich nicht sieht.\nWas du hier einfügst, gilt so lange, wie es NEUER ist als die ESI-Daten – danach übernimmt ESI automatisch wieder.',
        'ON (default): the pasted quantities apply permanently – even when ESI later delivers fresher data. What your jobs use or deliver afterwards is counted.\nOFF: they apply only as long as they are NEWER than the ESI data; after that ESI counts again.\nLeave it ON when ESI fundamentally cannot see this material – otherwise the value drops to 0 on the next fetch.':
            'AN (Standard): die eingefügten Mengen gelten dauerhaft – auch wenn ESI später frischere Daten liefert. Was deine Jobs danach verbrauchen oder liefern, zählt mit.\nAUS: sie gelten nur, solange sie NEUER sind als die ESI-Daten; danach zählt wieder ESI.\nAN lassen, wenn ESI dieses Material grundsätzlich nicht sieht – sonst fällt der Wert beim nächsten Abruf auf 0.',
        'ON: the ESI stock is ignored for this plan, only the pasted list counts.\nRunning and finished jobs still count – they are in no hangar and cannot be pasted at all.':
            'AN: der ESI-Lagerbestand wird für diesen Plan ignoriert, es zählt allein die eingefügte Liste.\nLaufende und fertige Jobs zählen weiter mit – die stehen in keinem Hangar und können gar nicht eingefügt werden.',
        'Per T2 item created through invention: datacores (fixed, from the blueprint recipe) plus a decryptor (selectable).\nSuccess chance, runs, ME and TE change live with the choice.\n\nThe total costs below are EXPECTED VALUES – in a single session you may need considerably more attempts if you are unlucky.':
            'Pro T2-Item, das über Invention entsteht: Datacores (fix, aus dem Blueprint-Rezept) + Decryptor (wählbar).\nErfolgschance, Runs, ME und TE ändern sich live mit der Wahl.\n\nDie Gesamtkosten unten sind ERWARTUNGSWERTE – in einer einzelnen Session kannst du bei Pech deutlich mehr Versuche brauchen.',
        "Save this build plan under a name \u2013 it then appears under \u201eMy build plans\u201c to work through.":
            "Diesen Bauplan benannt speichern \u2013 erscheint dann unter \u201eMeine Baupl\u00e4ne\u201c zum Abarbeiten.",
        'No market price available (capital ship) – this is the median price from public contracts (load contract prices in the capital area of the scanner). Not a real market price, only a reference value – alliance-internal contracts are not included.':
            'Kein Marktpreis vorhanden (Capital-Schiff) - das ist der Median-Preis aus öffentlichen Contracts (Contract-Preise laden im Capital-Bereich des Scanners). Kein echter Marktpreis, nur ein Richtwert - Allianz-interne Contracts sind darin nicht enthalten.',
        "FROZEN: the left stock column shows max(frozen state, live).":
            "EINGEFROREN: die linke Bestandsspalte zeigt max(Einfrier-Stand, live).",
        "The remaining runs are covered. The rest of \u201eRequired\u201c is already used in finished or running jobs.":
            "Die restlichen Runs sind gedeckt. Der Rest von \u201eBen\u00f6tigt\u201c steckt schon in fertigen oder laufenden Jobs.",
        "covered for the remaining runs \u2713":
            "gedeckt für die restlichen Runs \u2713",
        "was covered \u2013 {n} missing now":
            "war gedeckt \u2013 jetzt fehlen {n}",
        "{n} materials were already covered and are missing now \u2013 check \u201e{action}\u201c in the tools menu.":
            "{n} Materialien waren schon gedeckt und fehlen jetzt \u2013 siehe \u201e{action}\u201c im Werkzeuge-Men\u00fc.",
        "Check missing materials": "Fehlendes Material pr\u00fcfen",
        # emm910: derselbe Knopf, aber der Fall, in dem MoMa es NICHT
        # von selbst holen kann - dann ist "druecke das einmal" ein
        # falscher Rat, der Knopf endet im 403.
        "Advanced Broker Relations has never been read from EVE, and MoMa is "
        "not allowed to read it yet. Remove and re-link one character once "
        "under „Characters“ – then MoMa fetches it by itself. "
        "Until then it assumes level 0 and calculates the fees for changing "
        "an order too high.":
            'Advanced Broker Relations wurde noch nie aus EVE gelesen, und MoMa darf es noch nicht lesen. Entferne und verknüpfe einen Charakter einmal neu unter „Charaktere“ – dann holt MoMa es von selbst. Bis dahin nimmt MoMa Level 0 an und rechnet die Gebühren fürs Ändern einer Order zu hoch.',
        # emm909: Hinweis am blinkenden "Aus EVE uebernehmen"
        "Advanced Broker Relations has never been read from EVE. Without it "
        "MoMa assumes level 0 and calculates the fees for changing an order "
        "too high \u2013 press this once.":
            "Advanced Broker Relations wurde noch nie aus EVE gelesen. Ohne "
            "den Wert nimmt MoMa Level 0 an und rechnet die Geb\u00fchren "
            "f\u00fcrs \u00c4ndern einer Order zu hoch \u2013 einmal "
            "dr\u00fccken.",
        # emm907/emm908: echte Gebuehren und ehrlicher Zaehler
        "{n}\u00d7 repriced \u2013 broker fees paid so far: {fee} (CCP relist "
        "formula, including your Advanced Broker Relations). Counted only when "
        "the price of THIS order really changed.":
            "{n}\u00d7 nachgebessert \u2013 bisher bezahlte Broker-Geb\u00fchren: "
            "{fee} (CCP-Relist-Formel, inklusive deines Advanced Broker "
            "Relations). Gez\u00e4hlt wird nur, wenn sich der Preis GENAU "
            "DIESER Order wirklich ge\u00e4ndert hat.",
        # emm911: die Gebuehren stehen jetzt JE STUECK auf dem Einstand, und
        # gemessen wird an der Ziel-Marge statt an der Null.
        "This order has been repriced {n}\u00d7 \u2013 relist fees paid so far: "
        "{fee}, i.e. {per} per remaining unit ON TOP of your cost. With that "
        "the margin is {have} %, the minimum is {want} %. Those fees are sunk: "
        "the market has to move far enough that it works again. Until then "
        "\u201eNext\u201c SKIPS this order, because repricing again would only "
        "add more fees.":
            'Diese Order wurde {n}× nachgebessert – bisher bezahlte Relist-Gebühren: {fee}, also {per} je verbleibendem Stück OBENDRAUF auf deinen Einkauf. Damit liegt die Marge bei {have} %, das Minimum ist {want} %. Die Gebühren sind versunken: der Markt muss sich weit genug bewegen, bis es wieder aufgeht. Bis dahin ÜBERSPRINGT „Weiter“ diese Order – noch einmal nachbessern würde nur weitere Gebühren draufpacken.',
        # emm905: neue Lagerorte starten ausgeschaltet
        "{n} new location(s) found and switched OFF: {namen}. Switch them "
        "on in the list on the right if you want them counted.":
            "{n} neue(r) Ort(e) gefunden und AUSGESCHALTET: {namen}. "
            "Schalte sie rechts in der Liste ein, wenn sie mitz\u00e4hlen "
            "sollen.",
        # emm901: systemweite Taste fuer "Next" in Order update
        "Assign a key …": "Taste zuweisen …",
        "Change key (currently {k}) …":
            "Taste ändern (derzeit {k}) …",
        "Remove key": "Taste entfernen",
        "(System-wide keys only work on Windows)":
            "(Systemweite Tasten gehen nur unter Windows)",
        "Assign a key for „Next“":
            'Taste für „Weiter“ zuweisen',
        "Press the key you want to use.\nEscape cancels.":
            "Drücke die Taste, die du verwenden willst.\n"
            "Escape bricht ab.",
        "Use this key": "Diese Taste nehmen",
        "Key: {k}": "Taste: {k}",
        "Only letters, digits and F1–F12 can be used.":
            "Nur Buchstaben, Ziffern und F1–F12 sind möglich.",
        "⚠ A key without Ctrl/Alt/Shift belongs to MoMa system-wide "
        "while MoMa is running – it will no longer reach EVE chat or "
        "any other program. Ctrl+{k} is the safer choice.":
            "⚠ Eine Taste ohne Strg/Alt/Umschalt gehört MoMa "
            "systemweit, solange MoMa läuft – sie kommt dann "
            "nicht mehr im EVE-Chat oder in anderen Programmen an. "
            "Strg+{k} ist die sichere Wahl.",
        "Key for „Next“ removed.":
            'Taste für „Weiter“ entfernt.',
        "„Next“ now also responds to {k} – even while MoMa is "
        "in the background.":
            '„Weiter“ reagiert jetzt auch auf {k} – auch wenn MoMa im Hintergrund ist.',
        "Key saved, but system-wide keys only work on Windows.":
            "Taste gemerkt, aber systemweite Tasten gehen nur unter "
            "Windows.",
        "{k} is already taken by another program – „Next“ "
        "will not react to it. Please pick a different key.":
            '{k} ist schon von einem anderen Programm belegt – „Weiter“ reagiert darauf nicht. Bitte eine andere Taste wählen.',
        "{k} could not be registered ({why}).":
            "{k} konnte nicht angemeldet werden ({why}).",
        "Key: {k} (works while MoMa is in the background). Right-click to "
        "change.":
            "Taste: {k} (wirkt auch, wenn MoMa im Hintergrund ist). "
            "Rechtsklick zum Ändern.",
        "Right-click to assign a key.": "Rechtsklick, um eine Taste zuzuweisen.",
        "Ctrl": "Strg",
        "Shift": "Umschalt",
        # emm900: die Preishistorien laufen nach dem Rendern nach
        "⟳ Price history in the background … {s} s":
            "⟳ Preishistorie im Hintergrund … {s} s",
        "Price history {n} of {m} …":
            "Preishistorie {n} von {m} …",
        "The portfolio is complete. Only the price history of some items "
        "is still being fetched – the „Normal“ column fills in "
        "afterwards.":
            "Das Portfolio ist fertig. Nur die Preishistorie einiger Items "
            "wird noch geholt – die Spalte „Normal“ füllt "
            "sich danach.",
        # emm892: die Phasen des Portfolio-Ladens, im Ladeschirm und in
        # der Hintergrund-Anzeige
        "Transactions from ESI …": "Transaktionen von ESI …",
        "Reading transactions from the database …":
            "Transaktionen aus der Datenbank lesen …",
        "Assets from ESI …": "Bestand von ESI …",
        "Resolving item names …": "Item-Namen auflösen …",
        "Prices from the market snapshot …":
            "Preise aus dem Markt-Schnappschuss …",
        "Normal price levels (90 days) …":
            "Normalpreise (90 Tage) …",
        "Wallet and open orders …": "Kontostand und offene Orders …",
        "Live prices for your holdings …":
            "Live-Preise für deinen Bestand …",
        # emm894: Marktstatistik - Ranking der Regionen (Nutzer
        # 10.11.2026, "ich brauche ein ranking, von den Regionen wo ich
        # handeln willl").
        "Market stats": "Marktstatistik",
        # emm896: Karten statt Tabelle, zwei Klapp-Ebenen.
        "From stored price history \u2013 no new ESI calls. Compare \u201eitems\u201c before the rest.":
            "Aus gespeicherter Preishistorie \u2013 ohne neue ESI-Abrufe. "
            "Vergleiche erst \u201eItems\u201c, dann den Rest.",
        "Eve MoMa only has history for the items it has already looked at (scan, portfolio, build plan) \u2013 that is not the whole trade of a region. Two regions are only comparable when a similar number of items stands behind them. Player structures have no trade history at all: ESI keeps it per region only, so a structure shows what stood in its order book at your last scan.":
            "Eve MoMa hat Historie nur f\u00fcr die Items, die es schon "
            "angesehen hat (Scan, Portfolio, Bauplan) \u2013 das ist nicht "
            "der ganze Handel einer Region. Zwei Regionen sind nur "
            "vergleichbar, wenn \u00e4hnlich viele Items dahinterstehen. "
            "Spielerstrukturen haben gar keine Handelshistorie: ESI "
            "f\u00fchrt sie nur je Region, eine Struktur zeigt also, was "
            "beim letzten Scan in ihrem Orderbuch lag.",
        "{items} items \u00b7 {units} units \u00b7 traded on {days} of {span} days":
            "{items} Items \u00b7 {units} St\u00fcck \u00b7 gehandelt an {days} von "
            "{span} Tagen",
        "{n} of your scanned places here": "{n} deiner gescannten Orte hier",
        "biggest positions in the order book":
            "gr\u00f6\u00dfte Posten im Orderbuch",
        "Nothing in the book \u2013 scan this place once.":
            "Nichts im Orderbuch \u2013 diesen Ort einmal scannen.",
        "Scanned places without trade history":
            "Gescannte Orte ohne Handelshistorie",
        "{n} items": "{n} Items",
        "ITEMS": "ITEMS",
        # emm895: weniger Spalten (Nutzer 10.11.2026, "ordentliche
        # statistik weniger zahlen"). STUECK, TAGE und die beiden
        # ISK-Seiten des Orderbuchs sind raus - die Stueckzahl und die
        # Tage stehen jetzt im Tooltip der Region.
        "Reading market history …": "Marktverlauf wird gelesen …",
        "Region {id}": "Region {id}",
        "Region {id} (your {name})": "Region {id} (dort: {name})",
        "Structure {id}": "Struktur {id}",
        "unknown": "unbekannt",
        # emm888: Ladeanzeige fuer den Farbwelt-Wechsel (Nutzer 10.11.2026,
        # "ein Ladescreen dafuer waere gut, damit man nicht denkt, MoMa
        # stuerzt ab").
        "Switching colour scheme ...": "Farbwelt wird umgestellt ...",
        "Eve MoMa is not stuck, this only takes a moment.":
            "Eve MoMa hängt nicht fest, es dauert nur einen Moment.",
        # emm890: neuer Einstellungs-Aufbau (Nutzer 10.11.2026,
        # "kathegoriesire schoener, teile auf was sinnvoll ist").
        "TRADING": "HANDEL",
        "DATA & PERMISSIONS": "DATEN & BERECHTIGUNGEN",
        "DISPLAY & CONNECTION": "DARSTELLUNG & VERBINDUNG",
        # emm891: die Client-ID ist GANZ zu - der Entsperr-Knopf aus
        # emm890 ist weg, und mit ihm seine sieben Texte (Nutzer
        # 10.11.2026: "komplett sperren, kein button um selber was
        # einzugeben"). de_scan6 faengt Katalog-Waisen, darum raus.
        "The key of the ESI app that logs your characters in. Eve MoMa brings its own, so there is nothing to enter \u2013 the field is locked on purpose. If you run your OWN ESI application, change client_id in your settings.json.":
            "Der Schl\u00fcssel der ESI-Anwendung, die deine Charaktere anmeldet. Eve MoMa bringt einen eigenen mit, du musst hier also nichts eintragen \u2013 das Feld ist mit Absicht gesperrt. Wer eine EIGENE ESI-Anwendung betreibt, \u00e4ndert `client_id` in seiner settings.json.",
        # emm884: erledigte Orders leuchten ein paar Tage nach
        # (Community-Wunsch Spaceballs 2, Discord 09.11.2026).
        "Keep done orders for:": "Erledigte zeigen f\u00fcr:",
        "\u2714 BOUGHT": "\u2714 GEKAUFT",
        "\u2714 SOLD": "\u2714 VERKAUFT",
        "\u231b EXPIRED": "\u231b ABGELAUFEN",
        "\u2716 CANCELLED": "\u2716 STORNIERT",
        "\u2714 CLOSED": "\u2714 BEENDET",
        "today": "heute",
        "{n}d ago": "vor {n} T",
        "How long an order that is done stays visible at the BOTTOM of the list, greyed out and with the status it ended on: BOUGHT / SOLD when it was filled, EXPIRED or CANCELLED when it was not. Handy if you trade the same items again and again \u2013 you see what just went through without opening Transactions. 0 = off. Only orders at the current hub are shown, and the status is never guessed: EVE reports expired and cancelled orders itself, and an order that simply vanishes from the open ones is the filled one.":
            "Wie lange eine erledigte Order UNTEN in der Liste stehen bleibt, ausgegraut und mit dem Stand, auf dem sie geendet hat: GEKAUFT / VERKAUFT, wenn sie erf\u00fcllt wurde, ABGELAUFEN oder STORNIERT, wenn nicht. Praktisch, wenn du dieselben Items immer wieder handelst \u2013 du siehst, was gerade durchgegangen ist, ohne die Transaktionen zu \u00f6ffnen. 0 = aus. Gezeigt werden nur Orders am aktuellen Hub, und der Stand wird nie geraten: abgelaufene und stornierte meldet EVE selbst, und eine Order, die einfach aus den offenen verschwindet, ist die erf\u00fcllte.",
        # emm883: unbestaetigte Intervall-Uhr ("Next" geklickt, im Spiel
        # noch nichts getan). Das Fragezeichen ist in beiden Sprachen
        # dasselbe Zeichen - der Eintrag steht trotzdem hier, damit der
        # Text durch t() laeuft und kein Anzeigetext am Katalog vorbei
        # in einer UI-Datei steht (Regel 6).
        " (?)": " (?)",
        "NOT CONFIRMED. \u201eNext\u201c was clicked here on {since} \u2013 but the order has to be changed IN GAME, and EVE still reports the old timestamp for it. Your interval is {iv}, so the row is skipped until {due}. If you really repriced it, the next \u201eCheck orders\u201c confirms it and the \u201e(?)\u201c disappears. If you only misclicked, the waiting time drops away by itself and the row is due again.":
            'NICHT BESTÄTIGT. „Weiter“ wurde hier am {since} geklickt – geändert werden muss die Order aber IM SPIEL, und EVE meldet dazu weiterhin den alten Zeitstempel. Dein Intervall ist {iv}, deshalb wird die Zeile bis {due} übersprungen. Hast du wirklich nachgebessert, bestätigt das nächste „Orders prüfen“ es und das „(?)“ verschwindet. War es nur ein Verklicker, fällt die Wartezeit von selbst weg und die Zeile ist wieder dran.',
        # Market Stocks: schlanke Tabelle (emm874)
        "cost": "kostet",
        "{je} per fit × {ziel} = {voll} needed, {pct} covered.":
            "{je} je Fit × {ziel} = {voll} nötig, {pct} gedeckt.",
        "How many units are missing for your target. Hover a row for "
        "the full picture: per fit, the full target quantity and how "
        "much of it is covered.":
            "Wie viele Stück dir zu deinem Ziel fehlen. Die Zeile zeigt im "
            "Tooltip das ganze Bild: je Fit, die volle Zielmenge und wie "
            "viel davon gedeckt ist.",
        "What filling this gap costs: missing quantity times the Jita "
        "price, PLUS freight at your own rate once you have set one. "
        "The freight part is an estimate - your number, not a "
        "measured price. The row tooltip splits it up.":
            "Was es kostet, diese Lücke zu füllen: fehlende Stückzahl mal "
            "Jita-Preis, PLUS Fracht zu deinem eigenen Satz, sobald du "
            "einen gesetzt hast. Der Fracht-Anteil ist eine Schätzung - "
            "deine Zahl, kein gemessener Preis. Der Zeilen-Tooltip "
            "schlüsselt es auf.",
        "Units sitting in the sell orders at your trade hub. The "
        "tooltip says how many of them are under your price cap and "
        "how long the stock lasts at the region's daily volume.":
            "Stückzahl, die an deinem Handelsplatz in den Sell-Orders "
            "liegt. Der Tooltip sagt, wie viele davon unter deinem "
            "Preisdeckel liegen und wie lange der Bestand beim "
            "Tagesvolumen der Region reicht.",
        "{n} of them under your price cap.":
            "Davon {n} unter deinem Preisdeckel.",
        "Lasts {d} days at the region's daily volume.":
            "Reicht {d} Tage beim Tagesvolumen der Region.",
        # Market Stocks: Luecke frei Haus + Platz-Vergleich (emm872)
        "cheaper at": "günstiger bei",
        "here": "hier",
        "delivered: {isk} ISK": "frei Haus: {isk} ISK",
        "Buying one unit HERE (cheapest sell order on the book, "
        "cap ignored) against buying it in Jita and hauling it in. "
        "Grey means one of the two sides is missing - then it is no "
        "comparison, just the only option left.":
            "Ein Stück HIER kaufen (günstigste Sell-Order im Buch, ohne "
            "Deckel) gegen in Jita kaufen und herkarren. Grau heisst: eine "
            "der beiden Seiten fehlt - dann ist es kein Vergleich, sondern "
            "nur die übrige Möglichkeit.",
        "Jita {jita} + freight {fr} = {fh} per unit, times {n} missing.":
            "Jita {jita} + Fracht {fr} = {fh} je Stück, mal {n} fehlende.",
        "No freight rate set - enter one in the sell list or in Regional "
        "Trading, then this column fills.":
            "Kein Frachtsatz gesetzt - einen in der Verkaufsliste oder in "
            "Regional Trading eintragen, dann füllt sich diese Spalte.",
        "No Jita price or no volume for this item - nothing is invented "
        "here.":
            "Kein Jita-Preis oder kein Volumen zu diesem Item - hier wird "
            "nichts erfunden.",
        "Nothing on the book here - Jita is simply the only source, not "
        "the cheaper one.":
            "Hier liegt nichts im Buch - Jita ist schlicht die einzige "
            "Quelle, nicht die günstigere.",
        "No Jita price or no freight rate - the other side cannot be "
        "priced, so this is no comparison.":
            "Kein Jita-Preis oder kein Frachtsatz - die andere Seite lässt "
            "sich nicht bepreisen, das ist also kein Vergleich.",
        "Here {local} vs. Jita delivered {fh} - saves {diff} per unit, "
        "{ges} over the {n} missing.":
            "Hier {local} gegen Jita frei Haus {fh} - spart {diff} je Stück, "
            "{ges} über die {n} fehlenden.",
        "„delivered“ adds the freight at your rate ({satz} ISK/m3) - an "
        "estimate, your own number.":
            "„frei Haus“ schlägt die Fracht zu deinem Satz auf ({satz} "
            "ISK/m³) - eine Schätzung, deine eigene Zahl.",
        # Portfolio ohne Preise (emm870)
        "No price for this item yet (not in the market "
        "snapshot). Run a market scan at your hub – "
        "price, value and margin follow.":
            "Für dieses Item gibt es noch keinen Preis (nicht im "
            "Markt-Schnappschuss). Einmal Markt-Scan am Hub laufen lassen – "
            "Preis, Wert und Marge folgen.",
        "Prices not loaded yet – run or await the market "
        "scan. Value, P&L and total assets follow as soon "
        "as it finishes.":
            "Preise noch nicht geladen – Markt-Scan starten oder abwarten. "
            "Wert, G/V und Gesamtvermögen folgen, sobald er fertig ist.",
        "Add ship": "Schiff hinzufügen",
        "Paste another ship fit into this doctrine folder.":
            "Fügt diesem Doctrine-Ordner ein weiteres Schiffs-Fitting hinzu.",
        "ships {fits}/{ziel} · gap {isk} ISK":
            "Schiffe {fits}/{ziel} · Lücke {isk} ISK",
        "Sum over all ships in this folder - each ship keeps its own target and coverage below.":
            "Summe über alle Schiffe dieses Ordners – jedes Schiff behält unten sein eigenes Ziel und seine eigene Deckung.",
        "{n} ship(s)": "{n} Schiff(e)",
        "The doctrine this ship belongs to.":
            "Die Doctrine, zu der dieses Schiff gehört.",
        "Create new doctrine": "Neue Doctrine erstellen",
        "Create a doctrine first, then add its ships inside it („Add ship“ on the doctrine card).":
            "Erst eine Doctrine erstellen, dann ihre Schiffe darin einfügen („Schiff hinzufügen“ auf der Doctrine-Karte).",
        "New doctrine": "Neue Doctrine",
        "Doctrine name:": "Name der Doctrine:",
        "A doctrine named „{name}“ already exists.":
            "Eine Doctrine namens „{name}“ gibt es schon.",
        "Rename doctrine": "Doctrine umbenennen",
        "Rename doctrine…": "Doctrine umbenennen…",
        "Delete doctrine": "Doctrine löschen",
        "Delete doctrine?": "Doctrine löschen?",
        "Delete doctrine „{name}“ with its {n} ship(s)? The saved fits are lost.":
            "Doctrine „{name}“ mit ihren {n} Schiff(en) löschen? Die gespeicherten Fittings gehen verloren.",
        "No ships yet – press „Add ship“ and paste a fit from the game.":
            "Noch keine Schiffe – „Schiff hinzufügen“ drücken und ein Fitting aus dem Spiel einfügen.",
        "Ship/fit name (e.g. Retribution DPS)":
            "Schiffs-/Fit-Name (z. B. Retribution DPS)",
        "„{name}“ is a saved build plan. Write the changes back into it, or save them as a duplicate next to it?":
            "„{name}“ ist ein gespeicherter Bauplan. Änderungen in genau diesen Plan zurückschreiben, oder als Duplikat daneben speichern?",
        "Save as duplicate": "Als Duplikat speichern",
        "Name of the duplicate:": "Name des Duplikats:",
        "(in space)": "(im All)",
        "structure {id} (no access)": "Struktur {id} (kein Zugriff)",
        "Assets": "Assets",
        "ASSETS": "ASSETS",
        "Everything your linked characters own, grouped by station/structure. Start typing to filter: only characters and locations holding a matching item stay visible.":
            "Alles, was deine verknüpften Charaktere besitzen, gruppiert nach Station/Struktur. Tippe los zum Filtern: nur Charaktere und Orte mit einem passenden Item bleiben sichtbar.",
        "Item name, e.g. Retribution": "Itemname, z. B. Retribution",
        "No assets scope granted – re-link this character.":
            "Keine Assets-Berechtigung erteilt – verknüpfe diesen Charakter neu.",
        "Loading assets failed.": "Assets laden fehlgeschlagen.",
        "{n} character(s) · {m} location(s)": "{n} Charakter(e) · {m} Ort(e)",
        "{n} item type(s)": "{n} Item-Typ(en)",
        "Fitted":
            "Eingebaut",
        "Fleet hangar":
            "Flottenhangar",
        "Ship hangar":
            "Schiffshangar",
        "Drone bay":
            "Drohnenbucht",
        "Fighter bay":
            "Jägerbucht",
        "Fuel bay":
            "Treibstoffbucht",
        "Special hold":
            "Spezial-Laderaum",
        "Asset safety":
            "Asset-Safety",
        "Deliveries":
            "Lieferungen",
        "{inner} in {outer}":
            "{inner} in {outer}",
        "Loose in the hangar":
            "Lose im Hangar",
        "Click to fold this location's items in or out.":
            "Klappt die Items dieses Ortes ein oder aus.",
        "Ticks every position of this card again – the counterpart of „Untick fully covered“.":
            "Hakt alle Positionen dieser Karte wieder an – das Gegenstück zu „Voll gedeckte abwählen“.",
        "(buy)": "(kaufen)",
        "coverage {pct} % · {fits}/{ziel} ships":
            "Deckung {pct} % · {fits}/{ziel} Schiffe",
        "Exactly: {isk} ISK": "Genau: {isk} ISK",
        "{n}× buy": "{n}× Kauf",
        "{n}× no price": "{n}× ohne Preis",
        "{n}× Jita": "{n}× Jita",
        "Start with „Create new doctrine“ on the right, then add the ships inside the doctrine.":
            "Beginne rechts mit „Neue Doctrine erstellen“ und füge dann die Schiffe in der Doctrine ein.",
        "INDUSTRY": "INDUSTRIE",
        "(buy) = bought, not built (no recipe, or faction set to buy) – lands in the plan's shopping list.":
            "(kaufen) = wird gekauft, nicht gebaut (kein Rezept, oder Faction auf Kaufen) – landet in der Einkaufsliste des Plans.",
        "{n} buy item(s) included at market price":
            "{n} Kauf-Posten zum Marktpreis enthalten",
        "{n} item(s) without any price not included":
            "{n} Item(s) ohne jeden Preis nicht enthalten",
        "Build cost for ONE complete set of this doctrine (every fit once) - the same quick estimate as My build plans: your ME/structure defaults and job fee from the settings, scanned market prices for the materials. Buy-only items (faction set to buy, or no recipe) are counted at market price; only items without any price stay out, named in the note column.":
            'Baukosten für EINEN kompletten Satz dieser Doctrine (jedes Fit einmal) - dieselbe Schnellschätzung wie „Meine Baupläne“: deine ME-/Struktur-Vorgaben und Job-Gebühr aus den Einstellungen, gescannte Marktpreise für die Materialien. Nur-Kauf-Posten (Faction auf Kaufen, oder ohne Rezept) zählen zum Marktpreis mit; nur Items ohne jeden Preis bleiben draussen und stehen in der Notiz-Spalte.',
        "Multi-Hub is ON, but only {n} buy hub(s) could be resolved – check „Buy from“ A/B/C in the build plan (an unsaved plan starts with them empty; a structure may no longer be linked). Single-hub check against: {hub}":
            "Multi-Hub ist AN, aber nur {n} Kauf-Hub(s) liessen sich auflösen – prüfe „Buy from“ A/B/C im Bauplan (ein ungespeicherter Plan startet leer; eine Struktur ist vielleicht nicht mehr verlinkt). Einzel-Hub-Prüfung gegen: {hub}",
        "Multiply all by:": "Alles multiplizieren mit:",
        "Applied to every quantity above when you press Add.":
            "Wirkt beim Bestätigen auf jede Menge oben.",
        "Plan": "Plan",
        "quantity": "Menge",
        "gap: {isk} ISK": "Lücke: {isk} ISK",
        "Sum of the gap-cost column: missing quantity times the Jita price, over all positions.":
            "Summe der gap-cost-Spalte: fehlende Stückzahl mal Jita-Preis, über alle Positionen.",
        "{n} missing position(s) have no Jita price and are NOT in this sum.":
            "{n} fehlende Position(en) haben keinen Jita-Preis und stecken NICHT in dieser Summe.",
        "Copy missing (multibuy)": "Fehlendes kopieren (Multibuy)",
        "Copies every ticked position that is missing as Name<TAB>quantity - paste straight into EVE's multibuy.":
            "Kopiert jede angehakte Position mit Fehlmenge als Name<TAB>Menge - direkt in EVEs Multibuy einfügbar.",
        "{n} item(s) copied for EVE multibuy.":
            "{n} Item(s) für EVEs Multibuy kopiert.",
        "({n} without a resolved name skipped)":
            "({n} ohne aufgelösten Namen übersprungen)",
        "New multi build plan": "Neuer Multi-Bauplan",
        "Show card": "Karte zeigen",
        "This data is over an hour old - the market has moved on. Fetch again before you act on it.":
            "Diese Daten sind über eine Stunde alt - der Markt ist weitergezogen. Vor dem Handeln neu abrufen.",
        "EVE data (SDE) is missing - press „Load SDE“ (top right) first.":
            "Die EVE-Daten (SDE) fehlen - erst „SDE laden“ (oben rechts) drücken.",
        "Your EVE data is older than this version: press \u201eLoad SDE\u201c once (~140 MB). Until then MoMa plans invention copies without the game's run limit per copy (for example 30 for frigates).":
            "Deine EVE-Daten sind \u00e4lter als diese Version: einmal \u201eSDE laden\u201c dr\u00fccken (~140 MB). Bis dahin plant MoMa Invention-Kopien ohne die Run-Grenze des Spiels je Kopie (zum Beispiel 30 bei Fregatten).",
        "Decryptors: highest success chance (fewest invention attempts \u2013 the fastest here)":
            "Decryptoren: h\u00f6chste Erfolgschance (wenigste Invention-Versuche \u2013 hier am schnellsten)",
        "Loading build recipes…": "Baurezepte werden geladen…",
        "Nothing copied: {n} missing item(s), but none with a resolved name.":
            "Nichts kopiert: {n} fehlende Item(s), aber keines mit aufgelöstem Namen.",
        "Doctrine": "Doctrine",
        "build cost (1 set)": "Baukosten (1 Satz)",
        "profit (1 set)": "Profit (1 Satz)",
        "Sell value of one set at the GLOBAL trading place minus fees and the build cost. Items without a price there use the Jita sell price instead - the note column says so.":
            "Verkaufswert eines Satzes am GLOBALEN Handelsplatz minus Gebühren und Baukosten. Items ohne Preis dort nehmen stattdessen den Jita-Verkaufspreis - die Notiz-Spalte sagt es.",
        "Multi build plan": "Multi-Bauplan",
        "Select one or more doctrines in the list first.":
            "Erst eine oder mehrere Doctrinen in der Liste markieren.",
        "no price on global hub – Jita sell used for {n} item(s)":
            "kein Preis am globalen Hub – Jita-Verkaufspreis für {n} Item(s) genommen",
        "Not estimable: an end product has no sell price anywhere (global hub or Jita), or nothing is buildable.":
            "Nicht schätzbar: ein Endprodukt hat nirgends einen Verkaufspreis (globaler Hub oder Jita), oder nichts ist baubar.",
        "Deduct fitted rigs": "Gefittete Rigs abziehen",
        "Ships with fitted rigs cannot be sold on the market - rigs are DESTROYED on removal. ESI does not say whether a rig in a public contract is fitted or loose, so this conservatively treats every rig in a SHIP contract as fitted and deducts its market value. Contracts that only trade rigs (no ship) are not affected.": "Schiffe mit gefitteten Rigs lassen sich nicht am Markt verkaufen - Rigs werden beim Ausbau ZERSTOERT. ESI sagt bei oeffentlichen Contracts nicht, ob ein Rig gefittet oder lose ist; darum gilt hier konservativ jedes Rig in einem SCHIFFS-Contract als gefittet und sein Marktwert wird abgezogen. Contracts, die nur Rigs handeln (ohne Schiff), bleiben unberuehrt.",
        "{n} rig(s) {isk} deducted (probably fitted)": "{n} Rig(s) {isk} abgezogen (vermutlich gefittet)",
        "⚠ {n} rig(s) {isk} probably FITTED - lost on resale": "⚠ {n} Rig(s) {isk} vermutlich GEFITTET - beim Weiterverkauf verloren",
        "Last trade {n} days ago – this market has gone to sleep. The 30-day average still counts the old days.": "Letzter Handel vor {n} Tagen – dieser Markt ist eingeschlafen. Der 30-Tage-Schnitt zählt die alten Tage noch mit.",
        "Last trade {n} day(s) ago.": "Letzter Handel vor {n} Tag(en).",
        "Shifts every copied price relative to the best sell at the ACTIVE hub: +15 % copies 15 % ABOVE it, -15 % copies 15 % below, 0 % keeps the classic one-tick undercut. Prices are rounded DOWN to a valid EVE price (4 significant digits).": "Verschiebt jeden kopierten Preis relativ zum besten Sell am AKTIVEN Hub: +15 % kopiert 15 % DARUEBER, -15 % kopiert 15 % darunter, 0 % bleibt das klassische Ein-Tick-Unterbieten. Gerundet wird ABWAERTS auf einen gueltigen EVE-Preis (4 signifikante Stellen).",
        "{pct} % on the best sell applied – ": "{pct} % auf den besten Sell angewandt – ",
        "Quantity × packaged volume per unit ({v} m³).": "Menge × Stückvolumen verpackt ({v} m³).",
        "No volume in the SDE – „Load SDE“ refreshes it.": "Kein Volumen in der SDE – „SDE laden“ frischt es auf.",
        "incl. {isk} for {n} material(s) without an order book (scan price)": "davon {isk} für {n} Material(ien) ohne Orderbuch (Scan-Preis)",
        "⚠ {n} material(s) have neither an order book nor a scan price – the total is missing them": "⚠ {n} Material(ien) haben weder Orderbuch noch Scan-Preis – sie fehlen in der Summe",
        "Click to expand/collapse this doctrine.": "Klick klappt diese Doctrine auf oder zu.",
        "Not measured yet – press „Fetch market“ first.": "Noch nicht gemessen – erst „Markt abrufen“ drücken.",
        "Already covered, missing now – will be bought again:": "War schon gedeckt, fehlt jetzt – wird nachgekauft:",
        "Still missing for the remaining runs (NOT bought – ordinary demand):": "Fehlt noch für die restlichen Runs (wird NICHT gekauft – gewöhnlicher Bedarf):",
        "   … and {n} more": "   … und {n} weitere",
        "Add the {n} lost materials to the shopping list?": "Die {n} verlorenen Materialien auf die Einkaufsliste setzen?",
        "Shows what is missing and offers to buy it back: material that was already covered and is gone now. The ordinary remaining demand is listed too, but never bought automatically („bought is bought“).": "Zeigt, was fehlt, und bietet den Nachkauf an: Material, das schon gedeckt war und jetzt weg ist. Der gewöhnliche Restbedarf steht mit dabei, wird aber nie automatisch gekauft („gekauft ist gekauft“).",
        "Apply prices to the plan": "Preise in den Plan übernehmen",
        "Uses these order-book prices for the build cost of the plan, instead of the flat estimate. Same fetch as the numbers above - nothing is requested twice.": "Nimmt diese Orderbuch-Preise für die Baukosten des Plans, statt der pauschalen Schätzung. Derselbe Abruf wie die Zahlen oben – es wird nichts zweimal angefragt.",
        "Open the build plan again, then retry.": "Öffne den Bauplan erneut und versuche es dann noch einmal.",
        "{n} materials added to the shopping list.":
            "{n} Materialien in die Einkaufsliste \u00fcbernommen.",
        "(building)": "(wird gebaut)",
        "Reopen plan?": "Plan wieder \u00f6ffnen?",
        "Mark \u201e{name}\u201c as NOT finished again?\n\nIt then counts as open and appears in the work list again.\n\nThe material reservation stays OFF - switch it back on yourself if you need it.":
            "\u201e{name}\u201c wieder als NICHT abgeschlossen markieren?\n\nDer Plan gilt danach wieder als offen und taucht in der Arbeitsliste auf.\n\nDie Material-Reservierung bleibt AUS - schalte sie bei Bedarf selbst wieder ein.",
        "\u201e{name}\u201c is open again": "\u201e{name}\u201c ist wieder offen",
        "Reopen": "Wieder \u00f6ffnen",
        "Mark the plan as NOT finished again - it counts as open afterwards.":
            "Plan wieder als NICHT abgeschlossen markieren \u2013 er gilt danach als offen.",
        # ---- Sprachumschaltung ----
        "Language changed": "Sprache gewechselt",
        "The new language applies after a restart of "
        "EVE Motor Market.": "Die neue Sprache gilt nach einem Neustart von "
                             "EVE Motor Market.",
        # ---- Tooltips main_window.py (Sitzung 13) ----
        "If the tool helps you: donations go to my corporation in game.":
            "Wenn dir das Tool hilft: Spenden gehen ingame an meine Corporation.",
        "Fetches your real, currently open sell order prices from ESI - the \u201eIn sell order at\u201c column then shows the price you are ACTUALLY listing an item at right now (not just the theoretical target price).":
            "Holt deine echten, aktuell offenen Sell-Order-Preise von ESI - zeigt in der Spalte \u201eIn Sell-Order zu\u201c, zu welchem Preis du ein Item TATS\u00c4CHLICH gerade listest (nicht nur den theoretischen Zielpreis).",
        "Which columns are visible. Default: Qty, \u00d8 buy, Margin, Status, Orders \u2013 the rest can be switched on.":
            "Welche Spalten sichtbar sind. Standard: Menge, \u00d8-Kauf, Marge, Status, Orders \u2013 der Rest ist zuschaltbar.",
        "\u26a0 There is currently NO sell order at the destination. It traded there on {days} of the last 7 days \u2013 the market is alive, just empty. The destination price is the 30-day AVERAGE from history, not a price read off an order. Profit and margin are estimates.":
            "\u26a0 Am Ziel liegt derzeit KEINE Verkaufs-Order. Gehandelt wurde dort an {days} der letzten 7 Tage \u2013 der Markt ist also lebendig, nur leer. Der Zielpreis ist der 30-Tage-DURCHSCHNITT aus der Historie, keine abgelesene Order. Gewinn und Marge sind gesch\u00e4tzt.",
        "Buyer":
            "Kauft",
        "Seller":
            "Verkauft",
        "Who buys and who sells on this route. Whose purchases count for the purchase price is set with \u201eTrading characters\u201c in Portfolio and Order update; a character picked here is added to that list if it is limited.":
            "Wer auf dieser Strecke kauft und wer verkauft. Wessen K\u00e4ufe f\u00fcr den Einkaufspreis z\u00e4hlen, stellst du mit \u201eHandels-Charaktere\u201c im Portfolio und im Order-Update ein; ist diese Liste eingeschr\u00e4nkt, kommt ein hier gew\u00e4hlter Charakter dazu.",
        "Tick who trades. Only their sales count here. What the others buy is own use and does not lower your profit.":
            "Hake an, wer handelt. Nur deren Verk\u00e4ufe z\u00e4hlen hier. Was die anderen kaufen, ist Eigenbedarf und dr\u00fcckt deinen Gewinn nicht.",
        "Trading characters":
            "Handels-Charaktere",
        "Who trades. Profits only counts the sales of these characters. Their purchases give the purchase price in Portfolio, Order update and Profits. Tick every character that buys or sells for your trading \u2013 what one of them buys, another can sell.\nIf all or none are ticked, everybody counts, and each character uses their own purchases first.\nOnly Seller: what this character buys is for own use and gives no purchase price \u2013 unless a purchase clearly matches one of your sell orders.\nRight-click a name for \u201eOnly this\u201c.":
            "Wer handelt. In den Gewinnen z\u00e4hlen nur die Verk\u00e4ufe dieser Charaktere. Ihre K\u00e4ufe geben den Einkaufspreis im Portfolio, im Order-Update und in den Gewinnen. Hake jeden Charakter an, der f\u00fcr deinen Handel kauft oder verkauft \u2013 was einer kauft, darf ein anderer verkaufen.\nSind alle oder keiner angehakt, z\u00e4hlen alle, und jeder Charakter nimmt zuerst seine eigenen K\u00e4ufe.\nNur Verk\u00e4ufer: was dieser Charakter kauft, ist Eigenbedarf und gibt keinen Einkaufspreis \u2013 au\u00dfer ein Kauf passt eindeutig zu einer deiner Verkaufs-Orders.\nRechtsklick auf einen Namen f\u00fcr \u201eNur dieses\u201c.",
        "bought {a} \u00b7 sold {b}":
            "gekauft {a} \u00b7 verkauft {b}",
        "Suggested: Seller":
            "Vorschlag: Verk\u00e4ufer",
        "This character sells much more than they buy, and no goods of the others depend on these purchases. Click to take it.":
            "Dieser Charakter verkauft viel mehr, als er kauft, und keine Ware der anderen h\u00e4ngt an diesen K\u00e4ufen. Klicken zum \u00dcbernehmen.",
        "Purchase price unknown \u2013 {name} bought this item, but is set to Seller only. Their own purchases do not count (change it with \u201eTrading characters\u201c).":
            "Einkaufspreis unbekannt \u2013 {name} hat das Item gekauft, steht aber auf nur Verk\u00e4ufer. Eigene K\u00e4ufe z\u00e4hlen dann nicht (\u00e4ndern unter \u201eHandels-Charaktere\u201c).",
        "Trading characters changed \u2013 purchase prices are calculated again.":
            "Handels-Charaktere ge\u00e4ndert \u2013 die Einkaufspreise werden neu berechnet.",
        "Copy":
            "Kopieren",
        "Copied \u2713":
            "Kopiert \u2713",
        "One-time setup":
            "Einmalige Einrichtung",
        "Connect EVE once":
            "EVE einmalig verbinden",
        "Set this up once; from then on a single click on \u201eLink character\u201c is enough. Takes about 2 minutes.":
            "Einmal kurz einrichten, danach reicht f\u00fcr immer ein Klick auf \u201eCharakter verkn\u00fcpfen\u201c. Dauert ~2 Minuten.",
        "Open the EVE developer portal and log in (same credentials as in the game).":
            "EVE-Entwicklerportal \u00f6ffnen und einloggen (gleiche Zugangsdaten wie im Spiel).",
        "\u2460 Open EVE portal":
            "\u2460 EVE-Portal \u00f6ffnen",
        "There: \u201eCreate New Application\u201c. Connection Type: \u201eAuthentication & API Access\u201c. Enter these values:":
            "Dort \u201eCreate New Application\u201c. Connection Type: \u201eAuthentication & API Access\u201c. Diese Werte eintragen:",
        "Callback URL":
            "Callback-URL",
        "Pick the scopes from the list in the portal (use the search box). Name and description of the app are up to you.":
            "Die Scopes im Portal aus der Liste ausw\u00e4hlen (Suchfeld nutzen). Name/Beschreibung der App sind frei w\u00e4hlbar.",
        "Save, then copy the \u201eClient ID\u201c and paste it here:":
            "Speichern, dann die \u201eClient ID\u201c kopieren und hier einf\u00fcgen:",
        "Paste Client ID here":
            "Client ID hier einf\u00fcgen",
        "Later":
            "Sp\u00e4ter",
        "Done & save":
            "Fertig & speichern",
        "Please paste the Client ID.":
            "Bitte die Client ID einf\u00fcgen.",
        "Error":
            "Fehler",
        "An error occurred \u2013 the app keeps running.\n\nDetails were saved to:":
            "Es ist ein Fehler aufgetreten \u2013 die App l\u00e4uft weiter.\n\nDetails wurden gespeichert in:",
        "Where is the unit cost lowest before buying the materials on the market gets too expensive \u2013 and where does the reaction batch divide up best?":
            "Wo sind die St\u00fcckkosten am niedrigsten, bevor der Material-Einkauf am Markt zu teuer wird \u2013 und wo geht die Reaktions-Charge am besten auf?",
        "Choose hub + sale price, then \u201eCalculate\u201c. The tool finds the upper end of the curve by itself.":
            "Hub + Verkaufspreis w\u00e4hlen, dann \u201eBerechnen\u201c. Die Obergrenze der Kurve findet das Tool selbst.",
        "Recommendation (best score) \xb7 Efficiency quantity (lowest unit cost)  \xb7  \u26a0 Bottlenecks = material not available at the hub in full depth (rest estimated conservatively)":
            "Empfehlung (bester Score) \u00b7 Effizienz-Menge (minimale St\u00fcckkosten) \u00b7 \u26a0 Engp\u00e4sse = Material am Hub nicht in voller Tiefe verf\u00fcgbar (Rest konservativ gesch\u00e4tzt)",
        "Calculating \u2026 (one live fetch per required material, may take a moment)":
            "Berechne \u2026 (ein Live-Abruf pro ben\u00f6tigtem Material, kann etwas dauern)",
        "calculating \u2026":
            "wird berechnet \u2026",
        "Enter a sale price to get a quantity recommendation (no price, no profit/score).":
            "F\u00fcr eine Mengen-Empfehlung einen Verkaufspreis eingeben (ohne Preis kein Gewinn/Score).",
        " \u2013 your real limit: ":
            " \u2013 deine echte Grenze: ",
        "Building pays off throughout: the unit cost stays almost the same (~{cost}/unit) no matter how many you build. So there is NO \u201eoptimal\u201c upper quantity{limit}.":
            "Bauen lohnt sich hier durchgehend: die St\u00fcckkosten bleiben fast gleich (~{cost}/Stk), egal wie viele du baust. Es gibt also KEINE \u201eoptimale\u201c Menge nach oben{limit}.",
        "Efficiency quantity: {qty} \xb7 {cost}/unit \u2013 from here on, building more hardly gets any cheaper (minimum {minimum}/unit). Building less would cost more per unit.":
            "Effizienz-Menge: {qty} \u00b7 {cost}/Stk \u2013 ab hier wird Mehr-Bauen kaum noch g\u00fcnstiger (Minimum {minimum}/Stk). Weniger zu bauen w\u00e4re teurer pro St\u00fcck.",
        " \u2013 unit price here {cost}/unit, ~{saved}/unit cheaper than at odd quantities (paid batches fully used)":
            " \u2013 St\u00fcckpreis hier {cost}/Stk, ~{saved}/Stk g\u00fcnstiger als bei krummen Mengen (bezahlte Chargen voll genutzt)",
        "\u2697 Batches divide up almost evenly at {qty}: only {pct}% surplus{extra}":
            "\u2697 Chargen gehen fast glatt auf bei {qty}: nur {pct}% \u00dcberschuss{extra}",
        "\u2697 No reaction is run at all in this range \u2013 the need is covered from stock or bought. The surplus value says nothing here.":
            "\u2697 In diesem Bereich wird gar keine Reaktion selbst gebaut \u2013 der Bedarf ist aus Bestand gedeckt oder wird gekauft. Der Verschnitt-Wert sagt hier nichts aus.",
        "\u2697 No reaction surplus in this range \u2013 the batches divide up evenly.":
            "\u2697 Kein Reaktions-\u00dcberschuss in diesem Bereich \u2013 die Chargen gehen auf.",
        "Market absorption at the hub (\xd8 last {days} days): ~{week} units/week \xb7 ~{month} units/month":
            "Markt-Absorption am Hub (\u00d8 letzte {days} Tage): ~{week} St\u00fcck/Woche \u00b7 ~{month} St\u00fcck/Monat",
        "Market absorption: no trade history available for this item at the hub.":
            "Markt-Absorption: keine Handelshistorie f\u00fcr dieses Item am Hub verf\u00fcgbar.",
        "Replaces the flat price of the shopping list with real order-book prices \u2013 one live fetch per material, may take a moment with many reaction materials.":
            "Ersetzt den Flachpreis der Einkaufsliste durch echte Orderbuch-Preise \u2013 ein Live-Abruf pro Material, kann bei vielen Reaktionsmaterialien etwas dauern.",
        "Choose a hub, then \u201eCalculate\u201c.":
            "Hub w\u00e4hlen, dann \u201eBerechnen\u201c.",
        "Markup %":
            "Aufschlag %",
        "\u201eMarkup %\u201c = how much more your purchase costs because you clear out the cheap sell orders (order-book price vs. best ask). Traffic light: green up to +5 % \xb7 yellow +5\u201320 % \xb7 red above +20 % (market too thin for this quantity). Sorted by markup \u2013 most expensive first. Double-click shows the individual sell orders. \u201eNo order book\u201c: no offer at the hub. \u201eShort\u201c: not enough for the full quantity.":
            "\u201eAufschlag %\u201c = wie viel teurer dein Einkauf wird, weil du die billigen Sell-Orders leerr\u00e4umst (Orderbuch-Preis vs. bester Ask). Ampel: gr\u00fcn bis +5 % \u00b7 gelb +5\u201320 % \u00b7 rot \u00fcber +20 % (Markt zu d\u00fcnn f\u00fcr diese Menge). Sortiert nach Aufschlag \u2013 die teuersten zuerst. Doppelklick zeigt die einzelnen Sell-Orders. \u201eKein Orderbuch\u201c: kein Angebot am Hub. \u201eKnapp\u201c: reicht nicht f\u00fcr die volle Menge.",
        "Calculating \u2026 (\u00d7{qty}, one live fetch per material, please wait)":
            "Berechne \u2026 (\u00d7{qty}, ein Live-Abruf pro Material, bitte warten)",
        "Double-click a material to see the INDIVIDUAL sell orders the order-book price was calculated from \u2013 so you can check every number directly against the in-game market (price \xd7 quantity, cheapest first).":
            "Doppelklick auf ein Material zeigt die EINZELNEN Sell-Orders, aus denen der Orderbuch-Preis berechnet wurde \u2013 so kannst du jede Zahl direkt gegen den In-Game-Markt gegenpr\u00fcfen (Preis \u00d7 Menge, g\u00fcnstigste zuerst).",
        "Required quantity of <b>{name}</b>: {need} units. Below are the real sell orders at the hub (cheapest first) \u2013 the tool buys them from top to bottom until the required quantity is reached. \u201eUsed\u201c = how many units from this order went into the calculation.":
            "Ben\u00f6tigte Menge von <b>{name}</b>: {need} St\u00fcck. Unten die echten Sell-Orders am Hub (g\u00fcnstigste zuerst) \u2013 das Tool kauft sie von oben nach unten ab, bis die ben\u00f6tigte Menge erreicht ist. \u201eGenutzt\u201c = wie viele St\u00fcck aus dieser Order in die Rechnung eingingen.",
        "No sell offer for this material at the chosen hub \u2013 the tool keeps the flat price here.":
            "Kein Sell-Angebot f\u00fcr dieses Material am gew\u00e4hlten Hub \u2013 im Tool bleibt hier der Flachpreis stehen.",
        "Recalculating exact build quantities \u2026":
            "Rechne genaue Bau-Mengen nach \u2026",
        "Quantity":
            "Menge",
        "Sets the fine filters automatically.":
            "Setzt die Feinfilter automatisch.",
        "Blueprint time efficiency (fully researched = 20 %). Reduces build time.":
            "Blueprint-Zeiteffizienz (voll erforscht = 20 %). Senkt die Bauzeit.",
        "Minimum daily volume \u2013 so you can actually sell what you build.":
            "Mindest-Tagesvolumen \u2013 damit du das Gebaute auch absetzt.",
        "Only items from this sale price upwards.":
            "Nur Items ab diesem Verkaufspreis.",
        "\u26a0 No structure set up - please add an invention-capable structure in the Structures tab.":
            "\u26a0 Keine Struktur angelegt - bitte im Struktur-Tab eine Invention-f\u00e4hige Struktur hinzuf\u00fcgen.",
        "\u26a0 Please choose a structure for invention in the Structures tab.":
            "\u26a0 Bitte im Struktur-Tab eine Struktur f\u00fcr Invention w\u00e4hlen.",
        "Skills for success chance of:":
            "Skills f\u00fcr Erfolgschance von:",
        "This plan is FROZEN \u2013 the materials are bought.\n\nRemove \u201e{name}\u201c anyway? The plan stays frozen: only this end product and the pre-stages only it needs are dropped. All other runs in the run planner stay exactly as they are \u2013 what it would have used of shared pre-stages becomes surplus.":
            "Dieser Plan ist EINGEFROREN \u2013 das Material ist gekauft.\n\n\u201e{name}\u201c trotzdem entfernen? Der Plan bleibt eingefroren: nur dieses Endprodukt und die Vorstufen, die nur es braucht, fallen weg. Alle anderen Runs im Runplaner bleiben genau so \u2013 was es von gemeinsamen Vorstufen gebraucht h\u00e4tte, wird \u00dcberschuss.",
        # emm334: Industry Jobs + Plan umbenennen
        # Karten selber anordnen (emm775, loest die Account-Nummern ab)
        'Arrange yourself':
            'Selber anordnen',
        'Drag the cards where you want them with the left mouse button held '
        'down – into another column or to another place in the same one. Up '
        'to 5 columns, as deep as you like. Your arrangement is kept, also '
        'after restarting. The buttons on the cards keep working.':
            'Karten mit gehaltener linker Maustaste dorthin ziehen, wo du '
            'sie haben willst – in eine andere Spalte oder an eine andere '
            'Stelle derselben. Bis zu 5 Spalten, beliebig tief. Deine '
            'Anordnung bleibt erhalten, auch nach einem Neustart. Die '
            'Knöpfe auf den Karten bleiben bedienbar.',
        "CHARACTERS":
            "CHARAKTERE",
        "All on":
            "Alle an",
        "On":
            "An",
        "{n} character(s) hidden":
            "{n} Charakter(e) ausgeblendet",
        "Rename\u2026":
            "Umbenennen\u2026",
        "(close the plan first)":
            "(erst den Plan schlie\u00dfen)",
        "Rename build plan":
            "Bauplan umbenennen",
        "New name of the build plan:":
            "Neuer Name des Bauplans:",
        "A build plan named \u201e{name}\u201c already exists \u2013 choose another name.":
            "Einen Bauplan \u201e{name}\u201c gibt es schon \u2013 bitte einen anderen Namen w\u00e4hlen.",
        "Renamed to \u201e{name}\u201c \u2713":
            "Umbenannt in \u201e{name}\u201c \u2713",
        "Bought for only {buy} per unit \u2013 the freight is more than the purchase price, so it is shown in ISK, not percent.":
            "Nur f\u00fcr {buy} je St\u00fcck gekauft \u2013 die Fracht ist h\u00f6her als der Einkaufspreis, deshalb steht sie in ISK statt in Prozent.",
        "IN PROGRESS ({n})":
            "LAUFEND ({n})",
        "COMPLETED ({n})":
            "ERLEDIGT ({n})",
        "{n} running job(s)":
            "{n} laufende(r) Job(s)",
        "{name} ({n} runs)":
            "{name} ({n} Runs)",
        "Count in the profit total":
            "Im Gewinn-Total mitz\u00e4hlen",
        "Exclude from profit total":
            "Aus dem Gewinn-Total nehmen",
        "Include in profit total":
            "Wieder ins Gewinn-Total nehmen",
        " {n} excluded by you.":
            " {n} von dir ausgeschlossen.",
        "Tick removed for {items} \u2013 ESI shows no job for it on any linked character 30 minutes after ticking.":
            "Haken bei {items} entfernt \u2013 ESI kennt 30 Minuten nach dem Abhaken bei keinem verkn\u00fcpften Charakter einen Job dazu.",
        "\u00d8 {v} sold per day at the hub (last 30 days, market history).":
            "\u00d8 {v} verkauft je Tag am Hub (letzte 30 Tage, Markt-Historie).",
        "Profit per unit \u00f7 build cost per unit \u2013 the same margin as in the build plan, with your skills and structures (T2: one run, no decryptor). Settings in the build plan can raise it further.":
            "Gewinn je St\u00fcck \u00f7 Baukosten je St\u00fcck \u2013 dieselbe Marge wie im Bauplan, mit deinen Skills und Strukturen (T2: ein Run, kein Decryptor). Einstellungen im Bauplan k\u00f6nnen sie weiter erh\u00f6hen.",
        "skills, standings, industry jobs, blueprints":
            "Skills, Standings, Industrie-Jobs, Blaupausen",
        "implants":
            "Implantate",
        "stock in your hangars":
            "Bestand in deinen Hangars",
        "structure markets":
            "Struktur-M\u00e4rkte",
        "open in game":
            "Im Spiel \u00f6ffnen",
        "corporation hangar":
            "Hangar der Corp",
        "location hint":
            "Standort-Hinweis",
        "wallet and orders":
            "Wallet und Orders",
        "New ESI permissions \u2013 quick re-link please":
            "Neue ESI-Rechte \u2013 bitte kurz neu verlinken",
        "o7 Pilot!\nUnfortunately you have to link your characters again to enjoy the full functionality of Eve MoMa. But in return there are lots of new features \u2013 isn't that great?":
            "o7 Pilot!\nLeider musst du deine Charaktere neu verlinken, um die volle Funktionalit\u00e4t von Eve MoMa zu genie\u00dfen. Aber daf\u00fcr gibt\u2019s ganz viele neue Funktionen \u2013 ist das nicht toll?",
        "Don't remind me again for these permissions":
            "F\u00fcr diese Rechte nicht mehr erinnern",
        "Re-link now":
            "Jetzt neu verlinken",
        "Re-link":
            "Neu verlinken",
        "Log in again with {name} \u2013 renews the ESI permissions. Nothing is deleted. In the EVE login, pick {name}.":
            "Mit {name} neu einloggen \u2013 erneuert die ESI-Rechte. Es wird nichts gel\u00f6scht. Im EVE-Login {name} ausw\u00e4hlen.",
        "Sold/day":
            "Verkauft/Tag",
        "Units of the product sold per day at the hub (average of the last 30 days, market history). Amber below 5/day, red = no trade. ? = history not loaded yet.":
            "Verkaufte St\u00fcck des Produkts je Tag am Hub (Schnitt der letzten 30 Tage, Markt-Historie). Amber unter 5/Tag, rot = kein Handel. ? = Historie noch nicht geladen.",
        "Not loaded yet, or EVE has no market history for this item.":
            "Noch nicht geladen, oder EVE hat für dieses Item keinen Markt-Verlauf.",
        "Pick a category at the top first \u2013 then this shows the ones you do not own.":
            "Wähle oben zuerst eine Kategorie \u2013 dann zeigt das hier, was dir fehlt.",
        "None in your list right now.":
            "Gerade nichts davon in deiner Liste.",
        "Not traded at the hub in the last 30 days.":
            "In den letzten 30 Tagen am Hub nicht gehandelt.",
        "Thin market: only {v} sold per day.":
            "D\u00fcnner Markt: nur {v} verkauft je Tag.",
        # PREIS-TREND (emm499): neutral, nie gruen/rot (Scam-Warnlampe).
        "vs. 90d avg":
            "vs. \u00d8 90 Tage",
        "\u03947d":
            "\u03947T",
        "\u039430d":
            "\u039430T",
        "\u039490d":
            "\u039490T",
        "Current sell price vs. the 90-day average price at the hub (market history). Deliberately neutral: far ABOVE average can mean profit - or a short spike / market manipulation. The cell tooltip also shows the 7/30-day averages and the price movement. ? = history not loaded yet.":
            "Aktueller Sell-Preis gegen den 90-Tage-Durchschnittspreis am Hub (Markt-Historie). Bewusst neutral: weit \u00dcBER dem Durchschnitt kann Gewinn hei\u00dfen \u2013 oder ein kurzer Spike / Markt-Manipulation. Der Zell-Tooltip zeigt auch die 7/30-Tage-Schnitte und die Preisbewegung. ? = Historie noch nicht geladen.",
        "Price change vs. {n} days ago (market history of the hub region). Neutral on purpose - a big jump can be demand or manipulation.":
            "Preisbewegung gegen vor {n} Tagen (Markt-Historie der Hub-Region). Bewusst neutral \u2013 ein gro\u00dfer Sprung kann Nachfrage oder Manipulation sein.",
        "Current sell price vs. the 90-day average of the market history. Deliberately NOT colored: a price far above the average can mean market manipulation (scam) rather than profit. ? = history not loaded yet.":
            "Aktueller Sell-Preis gegen den 90-Tage-Durchschnitt der Markt-Historie. Bewusst NICHT gef\u00e4rbt: ein Preis weit \u00fcber dem Durchschnitt kann Markt-Manipulation (Scam) statt Gewinn hei\u00dfen. ? = Historie noch nicht geladen.",
        "Current sell price vs. the 90-day average of the market history.\n\u00d8 7d: {o7} \u00b7 \u00d8 30d: {o30} \u00b7 \u00d8 90d: {o90}\nChange: 7d {d7} \u00b7 30d {d30} \u00b7 90d {d90}":
            "Aktueller Sell-Preis gegen den 90-Tage-Durchschnitt der Markt-Historie.\n\u00d8 7T: {o7} \u00b7 \u00d8 30T: {o30} \u00b7 \u00d8 90T: {o90}\nBewegung: 7T {d7} \u00b7 30T {d30} \u00b7 90T {d90}",
        "Click to show or hide the running jobs":
            "Klicken zeigt oder versteckt die laufenden Jobs",
        "Count completed plans in the profit total":
            "Erledigte Pl\u00e4ne im Gewinn-Total mitz\u00e4hlen",
        "READY":
            "FERTIG",
        "MANUFACTURING":
            "FERTIGUNG",
        "REACTIONS":
            "REAKTIONEN",
        "SCIENCE":
            "FORSCHUNG",
        "NEXT DONE":
            "N\u00c4CHSTER FERTIG",
        "ready to deliver":
            "bereit zum Abliefern",
        "free slots":
            "Slots frei",
        "{r} running \u00b7 {f} ready \u00b7 {m} slots":
            "{r} laufend \u00b7 {f} fertig \u00b7 {m} Slots",
        "Jobs of {n} character(s) could not be read \u2013 not counted in the slots.":
            "Jobs von {n} Charakter(en) nicht lesbar \u2013 nicht in den Slots gez\u00e4hlt.",
        "{n} character(s) without known slot maximum (skills not loaded) \u2013 not counted in the slots.":
            "{n} Charakter(e) ohne bekanntes Slot-Maximum (Skills nicht geladen) \u2013 nicht in den Slots gez\u00e4hlt.",
        "(by hand)":
            "(von Hand)",
        "Set by hand\u2026":
            "Von Hand\u2026",
        "Choose the reprocessing implant per character yourself \u2013 e.g. when it sits in a jump clone (ESI only sees the active clone). Wins over the ESI detection.":
            "Reprocessing-Implantat je Charakter selbst w\u00e4hlen \u2013 z. B. wenn es in einem Jump-Clone steckt (ESI sieht nur den aktiven Clone). Geht vor die ESI-Erkennung.",
        "Reprocessing implants":
            "Reprocessing-Implantate",
        "ESI only sees the implants of the ACTIVE clone. If you reprocess in a jump clone, choose its implant here.":
            "ESI sieht nur die Implantate des AKTIVEN Clones. Reprocesst du in einem Jump-Clone, w\u00e4hle sein Implantat hier.",
        "Auto (ESI)":
            "Automatisch (ESI)",
        " Completed plans are not included.":
            " Erledigte Pl\u00e4ne z\u00e4hlen nicht mit.",
        "Copy Decryptor":
            "Decryptor kopieren",
        "Click copies the name of the decryptor chosen above \u2013 paste it into the in-game search.":
            "Klick kopiert den Namen des oben gew\u00e4hlten Decryptors \u2013 im Spiel in die Suche einf\u00fcgen.",
        "No decryptor chosen \u2013 nothing to copy.":
            "Kein Decryptor gew\u00e4hlt \u2013 nichts zu kopieren.",
        "Free science slots:": "Freie Science-Slots:",
        "Invention jobs at once:": "Invention-Jobs gleichzeitig:",
        "How many invention jobs run at the same time \u2013 one T1 copy each, one science slot each.\nLeft = 1 job (slow, 1 slot busy),\nright = all free science slots (as fast as possible).\nIt does NOT change how many T2 blueprints you get \u2013 that depends on quantity and decryptor.":
            "Wie viele Invention-Jobs gleichzeitig laufen \u2013 je eine T1-Kopie, je ein Science-Slot.\nLinks = 1 Job (langsam, 1 Slot belegt),\nrechts = alle freien Science-Slots (so schnell wie m\u00f6glich).\nDas \u00e4ndert NICHT, wie viele T2-Blaupausen du bekommst \u2013 das h\u00e4ngt an Menge und Decryptor.",
        "Copy your T1 original like this \u2192":
            "Kopiere dein T1-Original so \u2192",
        # Science-Stufen im Runplaner (emm411; Ort im Kopf: emm529)
        "no structure for science yet \u2013 set one in the Structures tab":
            "noch keine Struktur f\u00fcr Science \u2013 im Struktur-Reiter "
            "w\u00e4hlen",
        "Science slots \u2013 these runs go parallel to the build.":
            "Science-Slots \u2013 diese Runs laufen parallel zum Bau.",
        "Structures as assigned to invention and copying in the Structures "
        "tab; without its own choice, copying uses the invention structure.":
            "Strukturen wie im Struktur-Reiter für Invention und Kopieren "
            "zugewiesen; ohne eigene Wahl nutzt das Kopieren die "
            "Invention-Struktur.",
        "Copy your T1 originals for invention. Same numbers as the "
        "Invention tab \u2013 the slider there sets the parallel copies.":
            "Kopiere deine T1-Originale f\u00fcr die Invention. Dieselben "
            "Zahlen wie im Invention-Reiter \u2013 der Regler dort bestimmt "
            "die parallelen Kopien.",
        "Invention attempts after copying. Datacores and decryptors "
        "are on the shopping list.":
            "Invention-Versuche nach dem Kopieren. Datacores und "
            "Decryptoren stehen auf der Einkaufsliste.",
        "Copy job": "Kopierjob",
        "\u2713 You own {k} T1 copies with {have} runs in total and no original. That is enough for the {need} runs this plan uses ({inv} invention attempts + {bau} to build the T1 item). No copying needed.":
            "\u2713 Du besitzt {k} T1-Kopien mit zusammen {have} Runs und kein Original. Das reicht f\u00fcr die {need} Runs, die dieser Plan braucht ({inv} Invention-Versuche + {bau} f\u00fcr den Bau des T1-Teils). Kein Kopieren n\u00f6tig.",
        "\u26a0 You own {k} T1 copies with {have} runs in total and no original. This plan uses {need} runs ({inv} invention attempts + {bau} to build the T1 item) \u2013 {miss} runs are missing. Buy more T1 copies or the original.":
            "\u26a0 Du besitzt {k} T1-Kopien mit zusammen {have} Runs und kein Original. Dieser Plan braucht {need} Runs ({inv} Invention-Versuche + {bau} f\u00fcr den Bau des T1-Teils) \u2013 es fehlen {miss} Runs. Kauf weitere T1-Kopien oder das Original.",
        "\u2713 You own the T1 original: copy it as shown below, then start the invention jobs.":
            "\u2713 Du besitzt das T1-Original: kopiere es wie unten gezeigt und starte dann die Invention-Jobs.",
        "T1 COPIES FOR THE INVENTION": "T1-KOPIEN F\u00dcR DIE INVENTION",
        "Buy orders of the region could not be loaded \u2013 the buy prices come from this structure only.":
            "Die Kauf-Orders der Region lie\u00dfen sich nicht laden \u2013 die Kaufpreise stammen nur aus dieser Struktur.",
        "This buy order is at another place in the region. Because of the order ranges it competes with yours.":
            "Diese Kauf-Order steht an einem anderen Ort der Region. Wegen der Reichweiten konkurriert sie mit deiner.",
        "Another order of yours is ahead at {price}. Your own orders do not count as competition \u2013 you would only push down your own price.":
            "Eine andere deiner Orders liegt mit {price} vorn. Eigene Orders z\u00e4hlen nicht als Konkurrenz \u2013 du w\u00fcrdest nur dir selbst den Preis dr\u00fccken.",
        "Another order of yours is ahead at {price}. Your own orders do not count as competition \u2013 you would only outbid yourself.":
            "Eine andere deiner Orders liegt mit {price} vorn. Eigene Orders z\u00e4hlen nicht als Konkurrenz \u2013 du w\u00fcrdest dich nur selbst \u00fcberbieten.",
        "\u2713 own order ahead": "\u2713 eigene Order vorn",
        "Searching for useful extra copies \u2026": "Suche n\u00fctzliche Extra-Kopien \u2026",
        "Your stock covers this item completely. The plan builds none of it.":
            "Dein Lager deckt dieses Item ganz. Der Plan baut nichts davon.",
        "in stock \u2713 \u2013 no blueprint needed": "im Lager \u2713 \u2013 keine Blaupause n\u00f6tig",
        "Only needed to build a part that the plan takes from your stock.":
            "Nur n\u00f6tig f\u00fcr ein Teil, das der Plan aus deinem Lager nimmt.",
        "not used by this plan \u2013 no blueprint needed":
            "von diesem Plan nicht gebraucht \u2013 keine Blaupause n\u00f6tig",
        "Plan frozen \u2013 the freight rate of that moment is part of the saved material prices. Unfreeze to change it.":
            "Plan eingefroren \u2013 der Frachtsatz von damals steckt in den gespeicherten Materialpreisen. Zum \u00c4ndern auftauen.",
        "No T2 copy of your own found at your build structures, so the plan calculates with 0 % / 0 % to be safe. Enter the ME/TE of your copy (invented without a decryptor it has 2 % / 4 %).":
            "Keine eigene T2-Kopie an deinen Baustrukturen gefunden, deshalb rechnet der Plan zur Sicherheit mit 0 % / 0 %. Trag die ME/TE deiner Kopie ein (ohne Decryptor erfunden hat sie 2 % / 4 %).",
        "BLUEPRINT FOR BUILDING": "BLAUPAUSE ZUM BAUEN",
        "Copy T2 Blueprint": "T2-Blaupause kopieren",
        "Copy Blueprint": "Blaupause kopieren",
        "Inventable from your \u201e{t1}\u201c.\nCost and profit appear after a market scan for the hub at the top.":
            "Erfindbar aus deinem \u201e{t1}\u201c.\nKosten und Gewinn erscheinen nach einem Markt-Scan f\u00fcr den Hub oben.",
        "You can invent this T2 from a T1 blueprint you own. You do not own the T2 yet.":
            "Diese T2 kannst du aus einer deiner T1-Blaupausen erfinden. Die T2 selbst besitzt du noch nicht.",
        "You do not own this one (only with \u201eShow missing\u201c).":
            "Diese besitzt du nicht (nur mit \u201eFehlende\u201c).",
        "No prices yet \u2013 run \u201eMarket scan\u201c, then load again.":
            "Noch keine Preise \u2013 \u201eMarkt-Scan\u201c starten, dann neu laden.",
        "Legend":
            "Legende",
        "Every invention attempt uses one run of a T1 copy. You get T1 copies by copying your T1 original \u2013 or you already own some.":
            "Jeder Invention-Versuch verbraucht einen Run einer T1-Kopie. T1-Kopien bekommst du, indem du dein T1-Original kopierst \u2013 oder du besitzt schon welche.",
        "\u2190 tick this if you own T1 copies the plan does not see":
            "\u2190 anhaken, wenn du T1-Kopien besitzt, die der Plan nicht sieht",
        "No copying \u2013 start the invention jobs with your T1 copies \u2192":
            "Kein Kopieren \u2013 starte die Invention-Jobs mit deinen T1-Kopien \u2192",
        "Enough for {n} of the {a} planned attempts \u2013 {miss} runs missing.":
            "Reicht f\u00fcr {n} der {a} geplanten Versuche \u2013 es fehlen {miss} Runs.",
        "Your T1 copies: {k} with {r} runs": "Deine T1-Kopien: {k} mit {r} Runs",
        "(Not checked: blueprints in a corp hangar that Eve MoMa cannot read.)":
            "(Nicht gepr\u00fcft: Blaupausen in einem Corp-Hangar, den Eve MoMa nicht lesen darf.)",
        "\u26a0 Your T1 blueprint is not at a linked build structure ({orig} original(s), {kop} copies with {runs} runs elsewhere). It only counts once it lies there \u2013 move it or link that structure.":
            "\u26a0 Deine T1-Blaupause liegt nicht an einer verkn\u00fcpften Baustruktur ({orig} Original(e), {kop} Kopien mit {runs} Runs woanders). Sie z\u00e4hlt erst, wenn sie dort liegt \u2013 bring sie hin oder verkn\u00fcpfe die Struktur.",
        "your blueprint is not at a linked build structure":
            "deine Blaupause liegt nicht an einer verkn\u00fcpften Baustruktur",
        "Own T1 BPC": "Eigene T1-BPC",
        "Tick this if you own T1 COPIES of this blueprint that the plan cannot see \u2013 for example because they do not lie at a linked build structure. Enter how many runs they have together and how many copies there are. The plan then invents directly from them: no copying, no copy fee. If the runs are not enough, it says how many are missing.":
            "Hak das an, wenn du T1-KOPIEN dieser Blaupause besitzt, die der Plan nicht sieht \u2013 zum Beispiel, weil sie nicht an einer verkn\u00fcpften Baustruktur liegen. Trag ein, wie viele Runs sie zusammen haben und wie viele Kopien es sind. Der Plan erfindet dann direkt aus ihnen: kein Kopieren, keine Kopier-Geb\u00fchr. Reichen die Runs nicht, sagt er, wie viele fehlen.",
        "Runs of all your T1 copies of this blueprint together.":
            "Runs aller deiner T1-Kopien dieser Blaupause zusammen.",
        "How many T1 copies these are \u2013 one copy carries one invention job at a time.":
            "Wie viele T1-Kopien das sind \u2013 eine Kopie tr\u00e4gt immer nur einen Invention-Job.",
        "Copies:": "Kopien:",
        "One run of a T1 copy is used per attempt.":
            "Jeder Versuch verbraucht einen Run einer T1-Kopie.",
        "No original, but your copies carry enough runs: {bau} for building and {inv} invention attempts. No copying needed.":
            "Kein Original, aber deine Kopien tragen genug Runs: {bau} f\u00fcr den Bau und {inv} Invention-Versuche. Kein Kopieren n\u00f6tig.",
        "⚠ You do not own this T1 blueprint – buy the original "
        "before copying.":
            "⚠ Du besitzt diese T1-Blaupause nicht – kauf das "
            "Original, bevor du kopierst.",
        "⚠ Your T1 original is in a job right now – free again "
        "when it finishes.":
            "⚠ Dein T1-Original läuft gerade in einem Job – "
            "wieder frei, wenn er endet.",
        "you only own copies – not the original":
            "du besitzt nur Kopien – nicht das Original",
        "you do not own this original":
            "du besitzt dieses Original nicht",
        "You cannot copy from a copy: buy or research the T1 original first.":
            "Aus einer Kopie kann man nicht kopieren: kauf oder erforsche "
            "zuerst das T1-Original.",
        "step {s} (only {n} original(s))":
            "Schritt {s} (nur {n} Original(e))",
        "You cannot copy from a copy: the T1 original is busy in the "
        "copy job before – start this one when it is free again.":
            "Aus einer Kopie kann man nicht kopieren: das T1-Original ist "
            "im Kopierjob davor belegt – starte diesen, sobald es "
            "wieder frei ist.",
        "Click copies {r} \u2013 paste it into the field in game.":
            "Klick kopiert {r} \u2013 f\u00fcge es ingame ins Feld ein.",
        "{n} job(s)": "{n} Job(s)",
        "no character ticked": "kein Charakter angehakt",
        "Tick characters for \u201eCopy\u201c / \u201eInv\u201c under Build "
        "characters \u2013 then the jobs are spread over their science "
        "slots.":
            "Hake Charaktere bei \u201eCopy\u201c / \u201eInv\u201c unter Build "
            "characters an \u2013 dann werden die Jobs auf ihre Science-Slots "
            "verteilt.",
        "ESI: this job is finished \u2013 ready to deliver.":
            "ESI: dieser Job ist fertig \u2013 abholbereit.",
        "ESI: this job is running.": "ESI: dieser Job l\u00e4uft.",
        "{n} invention job(s) with {r} runs each \u2013 click copies {r}.":
            "{n} Invention-Job(s) mit je {r} Runs \u2013 Klick kopiert {r}.",
        "Click copies the decryptor name \u2013 the one chosen on the "
        "Invention tab.":
            "Klick kopiert den Decryptor-Namen \u2013 den im Invention-Reiter "
            "gew\u00e4hlten.",
        "{n} science slot(s) busy": "{n} Science-Slot(s) belegt",
        "done in \u2248{d}": "fertig in \u2248{d}",
        # Tages-Buchstabe in Dauer-Anzeigen ("2 d 20 h 24 m" / "2 T 20 h
        # 24 m") - Discord LRKR, emm412; h und m sind sprachgleich.
        "d": "T",
        # Firesales-Tab (emm413, Discord Str1k3r2k4 Case B)
        "Firesales": "Firesales",
        "Min. price": "Mindestpreis",
        "Contracts to check": "Contracts prüfen",
        "Min. discount": "Mindest-Rabatt",
        "Scan contracts": "Contracts scannen",
        "Scanning contracts …": "Contracts werden gescannt …",
        "The contract scan is already running.":
            "Der Contract-Scan läuft schon.",
        "Contract scan failed: {err}":
            "Contract-Scan fehlgeschlagen: {err}",
        "Each contract's content costs its own ESI call - the newest "
        "contracts are checked first, up to this cap.":
            "Der Inhalt jedes Contracts kostet einen eigenen ESI-Abruf - "
            "geprüft werden die neuesten zuerst, bis zu diesem Deckel.",
        "Public item-exchange contracts of the region, valued at the "
        "prices of your last market scan. BPCs and items without a "
        "price count as 0 - a contract can only look worse than it is, "
        "never better. Contracts that ASK for items are skipped (common "
        "scam pattern). Right-click a deal to open it in game.":
            "\u00d6ffentliche Item-Exchange-Contracts der Region, bewertet "
            "mit den Preisen deines letzten Markt-Scans. BPCs und Items "
            "ohne Preis z\u00e4hlen 0 - ein Contract kann nur schlechter "
            "aussehen, als er ist, nie besser. Contracts, die Items "
            "VERLANGEN, werden \u00fcbersprungen (typisches Scam-Muster). "
            "Rechtsklick auf einen Fund \u00f6ffnet ihn im Spiel.",
        "No scan yet - pick a place and press \u201eScan contracts\u201c.":
            "Noch kein Scan - Ort w\u00e4hlen und \u201eContracts "
            "scannen\u201c dr\u00fccken.",
        "Search at:": "Suchen bei:",
        "The contracts of this place's REGION are searched; jumps are "
        "counted from here. Your structures are listed too.":
            "Gesucht werden die Contracts der REGION dieses Orts; die "
            "Spr\u00fcnge z\u00e4hlen ab hier. Deine Strukturen stehen "
            "auch in der Liste.",
        "Value at:": "Bewerten zu:",
        "Sell price (list a sell order)":
            "Sell-Preis (Verkaufs-Order einstellen)",
        "Buy price (sell instantly)": "Buy-Preis (sofort verkaufen)",
        "Jumps": "Spr\u00fcnge",
        # ESI-Verzug am Materials-Reiter (emm424)
        "up to {n} used since the stock check":
            "bis zu {n} seit dem Bestands-Check verbraucht",
        "ESI reports your hangar only about once an hour. Jobs started "
        "after the last stock check have already used up to {n} of this "
        "in game - the stock shown here may not be there any more. "
        "The missing amounts of a frozen plan already take this into "
        "account.":
            "ESI meldet deinen Hangar nur etwa einmal pro Stunde. Jobs, die "
            "nach dem letzten Bestands-Check gestartet wurden, haben im "
            "Spiel schon bis zu {n} davon verbraucht - der hier gezeigte "
            "Bestand ist vielleicht nicht mehr da. Die Fehlmengen eines "
            "eingefrorenen Plans rechnen das schon ein.",
        "structure (no access)": "Struktur (kein Zugriff)",
        "Run a market scan first - the contract value comes from its "
        "sell prices.":
            "Erst einen Markt-Scan laufen lassen - der Contract-Wert "
            "kommt aus dessen Verkaufspreisen.",
        "Items": "Items",
        "Ask price": "Geforderter Preis",
        "Market value": "Marktwert",
        "Discount": "Rabatt",
        "Volume (m³)": "Volumen (m³)",
        "Issued": "Eingestellt",
        "Note": "Hinweis",
        "{n} deal(s) · checked {g} of {t} contracts (newest first) "
        "· {s} skipped (they ASK for items) · {f} failed":
            "{n} Deal(s) · {g} von {t} Contracts geprüft (neueste "
            "zuerst) · {s} übersprungen (sie VERLANGEN Items) "
            "· {f} fehlgeschlagen",
        "{n} BPC - counted as 0": "{n} BPC - zählt 0",
        "Open contract in game": "Contract ingame öffnen",
        "Enable „Open in game“ in the settings and link a "
        "character first.":
            "Erst „Ingame öffnen“ in den Einstellungen "
            "einschalten und einen Charakter verlinken.",
        "✅ Sent to „{name}“ – the contract window "
        "opens in game (this character must be logged in).":
            "✅ An „{name}“ geschickt – das Contract-"
            "Fenster öffnet sich im Spiel (dieser Charakter muss "
            "eingeloggt sein).",
        "{n} without market price - counted as 0":
            "{n} ohne Marktpreis - zählt 0",
        "Buy or not?": "Kaufen oder nicht?",
        "Checked {n} blueprint(s): {chg} changed, {same} already on their best decryptor, {skip} skipped (Own T2 BPC).":
            "{n} Blaupause(n) gepr\u00fcft: {chg} gewechselt, {same} hatten schon ihren besten Decryptor, {skip} \u00fcbersprungen (Eigene T2-BPC).",
        "\u26a0 No decryptor chosen yet \u2013 pick one or press \u201eAuto-Decryptor\u201c; building from your own copy? Tick \u201eOwn T2 BPC\u201c and enter its ME/TE.":
            "\u26a0 Noch kein Decryptor gew\u00e4hlt \u2013 einen w\u00e4hlen oder \u201eAuto-Decryptor\u201c dr\u00fccken; baust du aus deiner eigenen Kopie? \u201eEigene T2-BPC\u201c anhaken und ihre ME/TE eintragen.",
        "\u26a0 No decryptor chosen yet for: {items}. Invention tab: pick one or press \u201eAuto-Decryptor\u201c; building from your own copy? Tick \u201eOwn T2 BPC\u201c and enter its ME/TE.":
            "\u26a0 Noch kein Decryptor gew\u00e4hlt f\u00fcr: {items}. Invention-Reiter: einen w\u00e4hlen oder \u201eAuto-Decryptor\u201c dr\u00fccken; baust du aus deiner eigenen Kopie? \u201eEigene T2-BPC\u201c anhaken und ihre ME/TE eintragen.",
        "will be invented \u2697": "wird erfunden \u2697",
        "Buy Missing Blueprints": "Fehlende Blueprints kaufen",
        "Copies every blueprint of this plan that you own neither as an original nor as a copy \u2013 one original each, in EVE multibuy format. Make copies from it yourself for parallel jobs. Invented T2 copies are left out (they cannot be bought).":
            "Kopiert jede Blaupause dieses Plans, die du weder als Original noch als Kopie besitzt \u2013 je ein Original, im EVE-Multibuy-Format. Kopien f\u00fcr parallele Jobs ziehst du selbst daraus. Erfundene T2-Kopien bleiben drau\u00dfen (die kann man nicht kaufen).",
        "Blueprint ownership is not loaded yet \u2013 open the "
        "Blueprints tab or use Tools \u2192 \u201eLoad everything "
        "from ESI\u201c. Without it nobody knows which blueprints "
        "are missing.":
            "Der Blaupausen-Besitz ist noch nicht geladen \u2013 \u00f6ffne den "
            "Reiter Blueprints oder nimm Tools \u2192 \u201eAlles aus ESI "
            "laden\u201c. Ohne ihn wei\u00df niemand, welche Blaupausen fehlen.",
        "loading ownership \u2026":
            "Besitz wird geladen \u2026",
        "ownership not loaded \u2013 Tools \u2192 \u201eLoad everything from ESI\u201c":
            "Besitz nicht geladen \u2013 Tools \u2192 \u201eAlles aus ESI laden\u201c",
        "Blueprint ownership could not be loaded \u2013 use "
        "Tools \u2192 \u201eLoad everything from ESI\u201c.":
            "Der Blaupausen-Besitz konnte nicht geladen werden \u2013 nimm "
            "Tools \u2192 \u201eAlles aus ESI laden\u201c.",
        "Your blueprint ownership is incomplete \u2013 not read: {was}. Until then nobody knows which blueprints are really missing.":
            "Dein Blaupausen-Besitz ist unvollst\u00e4ndig \u2013 nicht gelesen: {was}. Bis dahin wei\u00df niemand, welche Blaupausen wirklich fehlen.",
        "If you keep no blueprints in the corp hangar of {names}, click \u201eI keep no blueprints there\u201c above the table \u2013 then this button works.":
            "Liegen im Corp-Hangar von {names} keine Blaupausen von dir, klicke \u00fcber der Tabelle auf \u201eDort habe ich keine Blaupausen\u201c \u2013 dann funktioniert dieser Knopf.",
        "No blueprint is missing \u2713 (invented T2 copies are not bought).":
            "Es fehlt keine Blaupause \u2713 (erfundene T2-Kopien werden nicht gekauft).",
        "{n} blueprint(s) copied \u2713 \u2013 paste into the in-game multibuy window.":
            "{n} Blaupause(n) kopiert \u2713 \u2013 im Spiel ins Multibuy-Fenster einf\u00fcgen.",
        "Whether the datacores and decryptors worked out in the Invention tab go into the shopping list.":
            "Ob die im Invention-Reiter ermittelten Datacores und Decryptoren auf die Einkaufsliste kommen.",
        # ---- Gewinn-Uebersicht: Archiv + festgeschriebener Gewinn (emm989) ----
        "Count archived plans in the profit total":
            "Archivierte Pl\u00e4ne im Gewinn-Total mitz\u00e4hlen",
        "Profit as it stood when each plan was completed. {mit} of {n} archived plans have a recorded profit; the others were completed without one and are NOT included.":
            "Gewinn, wie er beim Abschluss jedes Plans stand. {mit} von {n} archivierten Pl\u00e4nen haben einen gemerkten Gewinn; die anderen wurden ohne abgeschlossen und sind NICHT enthalten.",
        "Profit frozen when the plan was completed.":
            "Gewinn beim Abschluss des Plans festgeschrieben.",
        # ---- Auto-Decryptor mit drei Zielen (emm988) ----
        "Auto-Decryptor: most profit":
            "Auto-Decryptor: meister Gewinn",
        "Auto-Decryptor: fewest build slots":
            "Auto-Decryptor: wenigste Bauslots",
        # ---- Checkliste im Bauplan (emm1044) ----
        "Keep it": "Passt so",
        "I will get them": "Hole ich mir",
        "Go on anyway": "Trotzdem weiter",
        "Save now": "Speichern",
        "Not needed": "Brauche ich nicht",
        "Have it all": "Habe alles",
        "own selection": "eigene Auswahl",
        "Depth: {x}": "Tiefe: {x}",
        "Reprocessing: {x}": "Reprocessing: {x}",
        "Reprocessing: off": "Reprocessing: aus",
        "Reprocessing: ore + unrefined": "Reprocessing: Erz + Unrefined",
        "{x} per trip": "{x} je Fahrt",
        "Freight: {x}": "Fracht: {x}",
        "Decryptors: {n} of {m} chosen": "Decryptoren: {n} von {m} gew\u00e4hlt",
        "Invention jobs at once: 1": "Invention-Jobs gleichzeitig: 1",
        "Blueprints: not loaded yet": "Blaupausen: noch nicht geladen",
        "Blueprints: {n} missing": "Blaupausen: {n} fehlen",
        "Stages delivered: {n} of {m}": "Stufen abgeliefert: {n} von {m}",
        "Step {n} of {m}": "Schritt {n} von {m}",
        "Blueprints there?": "Blaupausen da?",
        "Turns green by itself once every blueprint of the plan is found in "
        "your hangars.":
            "Wird von selbst gr\u00fcn, sobald jede Blaupause des Plans in "
            "deinen Hangars gefunden ist.",
        "All jobs delivered?": "Alle Jobs abgeliefert?",
        "Turns green by itself once every stage in the Run planner is "
        "delivered.":
            "Wird von selbst gr\u00fcn, sobald jede Stufe im Runplaner "
            "abgeliefert ist.",
        "Everything here is green - go on to the next tab.":
            "Hier ist alles gr\u00fcn - weiter zum n\u00e4chsten Tab.",
        "First make every point on the left green. Click a point to see "
        "where it is set.":
            "Mach zuerst links jeden Punkt gr\u00fcn. Ein Klick auf einen Punkt "
            "zeigt dir, wo er eingestellt wird.",
        "Set by hand.":
            "Von Hand gesetzt.",
        "Right-click: switch the answer by hand.":
            "Rechtsklick: Antwort von Hand umschalten.",
        # ---- Haken in den Reitern, neuer Gewinn (emm1717) ----
        "Profit since last start":
            "Gewinn seit letztem Start",
        "Green check: production depth, reprocessing and freight are "
        "answered with Yes in the checklist.":
            "Gr\u00fcner Haken: Fertigungstiefe, Reprocessing und Fracht stehen "
            "in der Checkliste auf Ja.",
        "Green check: decryptor and invention time are answered with Yes in "
        "the checklist.":
            "Gr\u00fcner Haken: Decryptor und Invention-Zeit stehen in der "
            "Checkliste auf Ja.",
        "Green check: no blueprint is missing, or you said you will get it.":
            "Gr\u00fcner Haken: es fehlt keine Blaupause, oder du hast "
            "gesagt, dass du sie dir holst.",
        "Green check: saved, frozen and bought - all green in the checklist.":
            "Gr\u00fcner Haken: gespeichert, eingefroren und gekauft - in der "
            "Checkliste alles gr\u00fcn.",
        "Green check: every stage is completed and delivered.":
            "Gr\u00fcner Haken: jede Stufe ist fertig und abgeliefert.",
        "CHECKLIST":
            "CHECKLISTE",
        "Production depth set?":
            "Fertigungstiefe eingestellt?",
        "Not clicked in this plan yet - the pre-selected stage under Production depth applies.":
            "In diesem Plan noch nicht angeklickt - es gilt die vorgew\u00e4hlte Stufe unter Fertigungstiefe.",
        "Reprocessing set?":
            "Reprocessing eingestellt?",
        "Default: minerals are bought - no compressed ore, no unrefined reactions.":
            "Standard: Minerale werden gekauft - kein Compressed Ore, keine Unrefined-Reaktionen.",
        "Freight cost set?":
            "Frachtkosten eingestellt?",
        "Default: no freight cost is calculated.":
            "Standard: es werden keine Frachtkosten gerechnet.",
        "Decryptor chosen?":
            "Decryptor gew\u00e4hlt?",
        "Default: no decryptor.":
            "Standard: kein Decryptor.",
        "Invention jobs at once: set":
            "Invention-Jobs gleichzeitig: eingestellt",
        "Every blueprint runs 1 invention job at a time (slow). The Auto-Decryptor dropdown shares them out over your characters.":
            "Jede Blaupause l\u00e4uft mit 1 Invention-Job gleichzeitig (langsam). Das Auto-Decryptor-Dropdown teilt sie auf deine Charaktere auf.",
        "Materials bought?":
            "Material gekauft?",
        "Detected when you copy the list for Multibuy or go to the Shopping list in the shopping window.":
            "Erkannt, sobald du im Einkaufsfenster f\u00fcr Multibuy kopierst oder zur Einkaufsliste gehst.",
        "Plan frozen?":
            "Plan eingefroren?",
        "Freeze the plan before you buy - then its materials stay fixed and the shopping list lists it (not with Multi-Hub).":
            "Friere den Plan ein, bevor du einkaufst - dann bleibt sein Material fest und die Einkaufsliste f\u00fchrt ihn (nicht mit Multi-Hub).",
        "Plan saved?":
            "Plan gespeichert?",
        "Not saved yet - without saving the plan is gone when you close it.":
            "Noch nicht gespeichert - ohne Speichern ist der Plan nach dem Schlie\u00dfen weg.",
        "Click: shows you where this is set.":
            "Klick: zeigt dir, wo das eingestellt wird.",
        "Auto-Decryptor: highest success chance":
            "Auto-Decryptor: h\u00f6chste Erfolgschance",
        "Picks for every blueprint the decryptor with the HIGHEST SUCCESS CHANCE per invention attempt \u2013 the fewest attempts and datacores. Not necessarily the cheapest. Cards with \u201eOwn T2 BPC\u201c are left out.":
            "W\u00e4hlt f\u00fcr jede Blaupause den Decryptor mit der H\u00d6CHSTEN ERFOLGSCHANCE je Invention-Versuch \u2013 die wenigsten Versuche und Datacores. Nicht unbedingt der g\u00fcnstigste. Karten mit \u201eEigene T2-BPC\u201c bleiben aus.",
        "Auto-Decryptor: fastest build":
            "Auto-Decryptor: schnellster Bau",
        "Picks for every blueprint the decryptor that needs the FEWEST T2 copies for your quantity \u2013 fewer jobs to restart. Usually that is the one with the most runs per copy; where several need the same number of copies, the cheapest of them wins (no expensive decryptor where it saves no job). Usually costs more: such decryptors lower the success chance, so more invention attempts are needed. Cards with \u201eOwn T2 BPC\u201c are left out.":
            "W\u00e4hlt f\u00fcr jede Blaupause den Decryptor, der f\u00fcr deine Menge die WENIGSTEN T2-Kopien braucht \u2013 seltener Jobs nachlegen. Meist ist das der mit den meisten Runs je Kopie; brauchen mehrere gleich viele Kopien, gewinnt der g\u00fcnstigste (kein teurer Decryptor, wo er keinen Job spart). Kostet meist mehr: solche Decryptoren senken die Erfolgschance, es braucht also mehr Invention-Versuche. Karten mit \u201eEigene T2-BPC\u201c bleiben aus.",
        "Measures instead of guessing: sets the four decryptor settings one after the other (best time efficiency, most runs, highest chance, most profit), reads the real build time of the plan each time \u2013 copying and invention included \u2013 and keeps the fastest. Never slower than what was set. Takes a moment on large plans. Cards with \u201eOwn T2 BPC\u201c are left out.":
            "Misst statt zu raten: stellt die vier Decryptor-Einstellungen nacheinander ein (beste Zeiteffizienz, meiste Runs, h\u00f6chste Chance, meister Gewinn), liest jedes Mal die echte Bauzeit des Plans ab \u2013 mit Copying und Invention \u2013 und beh\u00e4lt die schnellste. Nie langsamer als das, was eingestellt war. Dauert bei gro\u00dfen Pl\u00e4nen einen Moment. Karten mit \u201eEigene T2-BPC\u201c bleiben aus.",
        "Comparing the decryptor settings by real build time \u2026":
            "Vergleiche die Decryptor-Einstellungen nach echter Bauzeit \u2026",
        "None of the four decryptor settings is faster than what was set \u2013 build time {d}. No decryptor changed.":
            "Keine der vier Decryptor-Einstellungen ist schneller als das, was eingestellt war \u2013 Bauzeit {d}. Kein Decryptor gewechselt.",
        "Fastest of the four decryptor settings: {wahl} \u2013 build time {neu} (before: {alt}). {n} blueprint(s) changed.":
            "Schnellste der vier Decryptor-Einstellungen: {wahl} \u2013 Bauzeit {neu} (vorher: {alt}). {n} Blaupause(n) gewechselt.",
        "best time efficiency":
            "beste Zeiteffizienz",
        "most runs per copy":
            "meiste Runs je Kopie",
        "highest success chance":
            "h\u00f6chste Erfolgschance",
        "most profit":
            "meister Gewinn",
        "Checked {n} blueprint(s): {chg} changed, {same} unchanged, {skip} skipped (Own T2 BPC).":
            "{n} Blaupause(n) gepr\u00fcft: {chg} gewechselt, {same} unver\u00e4ndert, {skip} \u00fcbersprungen (Eigene T2-BPC).",
        "Picks the best decryptor for every blueprint in this tab, one after the other: the lowest expected total cost for the current quantity. Cards with \u201eOwn T2 BPC\u201c are left out.":
            "W\u00e4hlt f\u00fcr jede Blaupause in diesem Reiter nacheinander den besten Decryptor: die niedrigsten erwarteten Gesamtkosten f\u00fcr die aktuelle Menge. Karten mit \u201eEigene T2-BPC\u201c bleiben aussen vor.",
        "Own T2 BPC (your own ME/TE)": "Eigene T2-BPC (deine ME/TE)",
        'Ticked = you build from your own researched copy: the invention for this end product is skipped and your ME/TE count. Same switch as „Own BPC“ in the „End products“ card.':
            'Angehakt = du baust aus deiner eigenen erforschten Kopie: die Invention für dieses Endprodukt entfällt, deine ME/TE zählen. Derselbe Schalter wie „Eigene BPC“ in der Karte „Endprodukte“.',
        "\u26a0 Own T2 BPC for this end product: the invention is skipped, your ME/TE count (below or in the \u201eEnd products\u201c card).":
            "\u26a0 Eigene T2-BPC f\u00fcr dieses Endprodukt: die Invention entf\u00e4llt, deine ME/TE z\u00e4hlen (darunter oder in der Karte \u201eEndprodukte\u201c).",
        "{n} runs already on hand as own BPC \u2013 fewer attempts needed":
            "{n} Runs schon als eigene BPC da \u2013 weniger Versuche n\u00f6tig",
        "\u221e \u00b7 largest job {need}":
            "\u221e \u00b7 gr\u00f6\u00dfter Job {need}",
        "Cap. {cap} \u00b7 largest job {need}":
            "Kap. {cap} \u00b7 gr\u00f6\u00dfter Job {need}",
        " \u26a0 not enough":
            " \u26a0 zu wenig",
        "Item type: not classified":
            "Item-Art: keine Einordnung",
        "This phase only starts once the previous one is completely finished \u2013 never at the same time.":
            "Diese Phase startet erst, wenn die vorherige komplett fertig ist \u2013 nie gleichzeitig.",
        "Item type: ":
            "Item-Art: ",
        "Facility tax charged by the structure owner (shown in the structure info). Goes into the job cost.":
            "Facility-Tax, die der Struktur-Besitzer verlangt (steht im Struktur-Info). Geht in die Job-Kosten.",
        "Assumed blueprint material efficiency (fully researched BPO = 10 %).":
            "Angenommene Blueprint-Materialeffizienz (voll erforschte BPO = 10 %).",
        "Search for the build system (e.g. type \u201eJita\u201c). Sets the cost index (live from ESI) and the security automatically.":
            "Bau-System suchen (z. B. \u201eJita\u201c tippen). Setzt den Kosten-Index (live aus ESI) und die Sicherheit automatisch.",
        "Security":
            "Sicherheit",
        # emm704 - Scanner-Kategoriefilter ist jetzt Mehrfachauswahl; der
        # alte Einzahl-Text ("dieser Kategorie") ist damit entfallen.
        "Only items of the ticked categories (ships, modules, ammo \u2026) - all ticked = no filter. Needs the SDE \u2013 \u201eLoad SDE\u201c.":
            "Nur Items der angehakten Kategorien (Schiffe, Module, Munition \u2026) \u2013 alle angehakt = kein Filter. Braucht die SDE \u2013 \u201eSDE laden\u201c.",
        "Filter by item category - all checked = no filter. Needs \u201eLoad SDE\u201c once.":
            "Nach Item-Kategorie filtern \u2013 alle angehakt = kein Filter. Braucht einmal \u201eSDE laden\u201c.",
        # emm705 - derselbe Filter in My Blueprints, ohne den SDE-Hinweis
        # (dort sind die Rezepte zum Anzeigen der Tabelle ohnehin geladen).
        "Filter by item category - all checked = no filter.":
            "Nach Item-Kategorie filtern \u2013 alle angehakt = kein Filter.",
        # emm706 - "Eigene T2-BPC" blendet die Invention-Karte aus; die kleine
        # Rueckfall-Karte sagt jetzt WARUM (zwei Gruende, zwei Texte) und
        # warnt, wenn die eigenen Runs die Planmenge nicht decken.
        # emm710 - neutral formuliert: der Haken setzt sich auch von selbst,
        # sobald ESI eine eigene Kopie findet; "Du hast angehakt" war falsch.
        # emm716 - praezisiert: die Automatik greift nur noch beim Oeffnen
        # aus My Blueprints auf eine eigene Kopie (Sidebar/Scanner neutral).
        "\u201eOwn T2 BPC\u201c is active for this item, so no invention is planned - decryptor, success chance and copies have no effect and are hidden. It is ticked automatically when you open the plan from My Blueprints on your own copy; untick it to plan invention again.":
            "F\u00fcr dieses Item ist \u201eEigene T2-BPC\u201c aktiv \u2013 es ist keine Invention geplant, deshalb wirken Decryptor, Erfolgschance und Kopien nicht und sind ausgeblendet. Der Haken wird automatisch gesetzt, wenn du den Plan \u00fcber My Blueprints auf deiner eigenen Kopie \u00f6ffnest; Haken entfernen, um wieder Invention zu planen.",
        "\u26a0 Your copy covers {haben} run(s), the plan needs {noetig}. The missing ones would have to be invented or bought - the plan still calculates 0 ISK invention cost for them.":
            "\u26a0 Deine Kopie deckt {haben} Run(s), der Plan braucht {noetig}. Die fehlenden m\u00fcsstest du erfinden oder kaufen \u2013 der Plan rechnet daf\u00fcr trotzdem mit 0 ISK Invention-Kosten.",
        "Only items of this race (mainly relevant for ships - modules/ammo usually have no race assigned in the SDE and stay visible whatever you choose).":
            "Nur Items dieser Rasse (v.a. bei Schiffen relevant - Module/Munition haben meist keine Rassen-Zuordnung in der SDE und bleiben bei jeder Wahl sichtbar).",
        "Race/faction":
            "Rasse/Fraktion",
        "Time window":
            "Zeitfenster",
        '„Load SDE“, then „Find blueprints“ (after „Market scan“ at the top).':
            '„SDE laden“, dann „Blaupausen suchen“ (nach „Markt-Scan“ oben).',
        "These ships are practically never traded in Jita via normal market orders, but via contracts (often alliance-internal, null/lowsec). \u201eLoad contract prices\u201c looks up public contracts as a reference - \u00d8 daily volume/volatility do not exist for them (no price history for contracts in ESI), so you get \u201eActive contracts\u201c/\u201ePrice range\u201c instead.":
            "Diese Schiffe werden in Jita praktisch nie \u00fcber normale Marktorders gehandelt, sondern \u00fcber Contracts (oft Allianz-intern, Null-/Lowsec). \u201eContract-Preise laden\u201c sucht \u00f6ffentliche Contracts als Richtwert - \u00d8 Tagesvolumen/Volatilit\u00e4t gibt's daf\u00fcr nicht (keine Preis-Historie f\u00fcr Contracts in ESI), deshalb \u201eAktive Contracts\u201c/\u201ePreisspanne\u201c statt dessen.",
        "This item needs no invention (T1/BPO) - ME/TE still apply, e.g. if your own blueprint is already researched.":
            "Dieses Item braucht keine Invention (T1/BPO) - ME/TE gelten trotzdem, z.B. wenn deine eigene Blaupause schon erforscht ist.",
        "No item in this build plan needs invention (either everything is T1/BPO, or invention is switched off in the build settings).":
            "Kein Item in diesem Bauplan braucht Invention (entweder alles T1/BPO, oder Invention ist in den Bau-Einstellungen ausgeschaltet).",
        "How likely the planned attempts are really enough.\nHigher = more attempts, more datacores, more certain to finish - but more expensive.\nThis does NOT change the success chance per attempt.\nAlso affects \u201eAuto-Decryptor\u201c: at high certainty, decryptors with a better success chance pay off sooner.\nApplies to this build plan only; a new one starts again at {pct} %.":
            "Wie wahrscheinlich die geplanten Versuche wirklich reichen.\nH\u00f6her = mehr Versuche, mehr Datacores, sicherer fertig - aber teurer.\nDas \u00e4ndert NICHT die Erfolgschance je Versuch.\nWirkt auch auf \u201eAuto-Decryptor\u201c: bei hoher Sicherheit lohnen Decryptoren mit besserer Erfolgschance eher.\nGilt nur f\u00fcr diesen Bauplan; ein neuer startet wieder bei {pct} %.",
        "pinned":
            "fixiert",
        'weakest character ticked for „Inv“ that may start this job – the jobs are spread over them':
            'schwächster Charakter mit dem Haken „Inv“, der diesen Job starten darf – die Jobs werden auf diese verteilt',
        "frozen plan":
            "eingefrorener Plan",
        "\u26a0 Your copies cover {haben} run(s), the plan needs {noetig}. The other {rest} run(s) are invented \u2013 datacores and decryptors for them are on the shopping list, and the material is calculated with the weaker ME of copy and invention.":
            "\u26a0 Deine Kopien decken {haben} Run(s), der Plan braucht {noetig}. Die \u00fcbrigen {rest} Run(s) werden erfunden \u2013 Datacores und Decryptoren daf\u00fcr stehen auf der Einkaufsliste, und das Material wird mit der schw\u00e4cheren ME aus Kopie und Invention gerechnet.",
        "Explains this page step by step: what it is for and what the buttons do.":
            "Erkl\u00e4rt diese Seite Schritt f\u00fcr Schritt: wof\u00fcr sie da ist und was die Kn\u00f6pfe tun.",
        "Your saved build plans. This help explains the buttons of this page.":
            "Deine gespeicherten Baupl\u00e4ne. Diese Hilfe erkl\u00e4rt die Kn\u00f6pfe dieser Seite.",
        "The number is the priority":
            "Die Nummer ist die Priorit\u00e4t",
        "Plan #1 gets stock and reserved material first; the plans behind it buy the rest.":
            "Plan #1 bekommt Bestand und reserviertes Material zuerst; die Pl\u00e4ne dahinter kaufen den Rest.",
        "Switch it on and drag the cards into your order. That order is the priority.":
            "Einschalten und die Karten in deine Reihenfolge ziehen. Diese Reihenfolge ist die Priorit\u00e4t.",
        "Display only: frozen plans first by progress, plans in the making below, finished ones last. The priority stays your own order.":
            "Nur die Anzeige: eingefrorene Pl\u00e4ne zuerst nach Fortschritt, Pl\u00e4ne in Arbeit darunter, fertige zuletzt. Die Priorit\u00e4t bleibt deine eigene Reihenfolge.",
        "Progress bar":
            "Fortschrittsbalken",
        "Built units of planned units, read from your EVE jobs when the page opens. \u201e(shared)\u201c: another plan builds the same end product.":
            "Gebaute St\u00fcck von geplanten St\u00fcck, gelesen aus deinen EVE-Jobs beim \u00d6ffnen der Seite. \u201e(shared)\u201c: ein anderer Plan baut dasselbe Endprodukt.",
        "The lock: reserved material":
            "Das Schloss: reserviertes Material",
        "Reserves the material of this plan, so other plans buy their own. Amber means reserved.":
            "Reserviert das Material dieses Plans, damit andere Pl\u00e4ne ihr eigenes kaufen. Amber hei\u00dft reserviert.",
        "Frozen plans":
            "Eingefrorene Pl\u00e4ne",
        "Freeze a plan in the build plan window before buying: prices and quantities stay as they are that day.":
            "Friere einen Plan im Bauplan-Fenster ein, bevor du einkaufst: Preise und Mengen bleiben wie an dem Tag.",
        "Tick several plans and they become one. The round arrow on the merged card splits them again.":
            "Mehrere Pl\u00e4ne anhaken und sie werden einer. Der runde Pfeil auf der Karte trennt sie wieder.",
        "Opens the archive. A completed plan gets there with the button on its card; nothing is deleted.":
            "\u00d6ffnet das Archiv. Ein abgeschlossener Plan kommt mit dem Knopf auf seiner Karte dorthin; gel\u00f6scht wird nichts.",
        "Profit overview":
            "Gewinn-\u00dcbersicht",
        "Profit per plan after fees. Untick a plan to leave it out of the total.":
            "Gewinn je Plan nach Geb\u00fchren. Ohne Haken z\u00e4hlt ein Plan nicht in die Summe.",
        "That is this page":
            "Das ist diese Seite",
        "Open this help again any time with the \u201e?\u201c button.":
            "Diese Hilfe \u00f6ffnest du jederzeit wieder mit dem \u201e?\u201c-Knopf.",
        "T2 copies needed":
            "Ben\u00f6tigte T2-Kopien",
        "T1 copies needed":
            "Ben\u00f6tigte T1-Kopien",
        "Invented":
            "Erfunden",
        "invented \u2713":
            "erfunden \u2713",
        "Invention attempts already started, of the attempts this plan needs. Counted since the plan was frozen.":
            "Schon gestartete Invention-Versuche, von den Versuchen, die dieser Plan braucht. Gez\u00e4hlt wird seit dem Einfrieren des Plans.",
        "Plan not frozen \u2013 invention jobs are not counted here.":
            "Plan nicht eingefroren \u2013 Invention-Jobs werden hier nicht gez\u00e4hlt.",
        "All invention attempts for this blueprint are started or done \u2013 no more copies needed.":
            "Alle Invention-Versuche f\u00fcr diese Blaupause sind gestartet oder fertig \u2013 es braucht keine Kopien mehr.",
        "Just delivered ({teile}) \u2013 EVE's blueprint list does not show these copies yet.":
            "Gerade abgeholt ({teile}) \u2013 EVEs Blaupausen-Liste zeigt diese Kopien noch nicht.",
        "Plan not frozen \u2013 invention jobs are not taken off yet. Freeze the plan, then this list shows what is still needed and ticks off what is invented.":
            "Plan nicht eingefroren \u2013 Invention-Jobs werden noch nicht abgezogen. Friere den Plan ein, dann zeigt diese Liste, was noch gebraucht wird, und hakt ab, was erfunden ist.",
        "\u26a0 Also needed by other open plans \u2013 copies and copy jobs count for each of them: {liste}":
            "\u26a0 Auch von anderen offenen Pl\u00e4nen gebraucht \u2013 Kopien und Kopierjobs z\u00e4hlen f\u00fcr jeden davon: {liste}",
        "In copy jobs":
            "In Kopierjobs",
        "Running copy jobs of all your characters ({teile}). Their runs count as yours here.":
            "Laufende Kopierjobs aller deiner Charaktere ({teile}). Ihre Runs z\u00e4hlen hier wie deine.",
        "Who has them":
            "Wer hat sie",
        "Per character: number \u00d7 runs each. Counted are the free blueprints at your linked build structures, corporation hangars included \u2013 blueprints in running jobs are not free.":
            "Je Charakter: Anzahl \u00d7 Runs je St\u00fcck. Gez\u00e4hlt werden die freien Blaupausen an deinen verkn\u00fcpften Baustrukturen, Corp-Hangars eingeschlossen \u2013 Blaupausen in laufenden Jobs sind nicht frei.",
        "{name} (in a job)":
            "{name} (im Job)",
        "{name} (just back from a job)":
            "{name} (gerade aus dem Job zur\u00fcck)",
        "T1 originals needed":
            "Ben\u00f6tigte T1-Originale",
        "Lists every T1 blueprint copy this plan makes for invention: how many copies, runs per copy and runs in total, and what you own.":
            "Listet jede T1-Blaupausen-Kopie, die dieser Plan f\u00fcr die Invention macht: wie viele Kopien, Runs je Kopie und Runs zusammen, und was du hast.",
        "Lists every T1 original this plan copies from: copy jobs, copies and runs in total, and whether you own it.":
            "Listet jedes T1-Original, von dem dieser Plan kopiert: Kopierjobs, Kopien und Runs zusammen, und ob du es hast.",
        "The T1 originals this plan copies from, with all copy runs together. Compare it with your hangar before you start. EVE's blueprint list can be up to an hour behind \u2013 an original that just came back from a job is yours.":
            "Die T1-Originale, von denen dieser Plan kopiert, mit allen Kopier-Runs zusammen. Vergleiche sie mit deinem Hangar, bevor du startest. EVEs Blaupausen-Liste kann bis zu einer Stunde alt sein \u2013 ein Original, das gerade aus einem Job zur\u00fcckkam, geh\u00f6rt dir.",
        "The T1 copies this plan makes for invention, with all runs together \u2013 the same numbers as \u201eCopying\u201c in the Run planner. Compare it with your hangar before you start the invention. Running copy jobs count with their runs. In a frozen plan, invention attempts that are already started are taken off.":
            "Die T1-Kopien, die dieser Plan f\u00fcr die Invention macht, mit allen Runs zusammen \u2013 dieselben Zahlen wie \u201eCopying\u201c im Run planner. Vergleiche sie mit deinem Hangar, bevor du die Invention startest. Laufende Kopierjobs z\u00e4hlen mit ihren Runs mit. Bei einem eingefrorenen Plan werden schon gestartete Invention-Versuche abgezogen.",
        "Blueprint original":
            "Blaupausen-Original",
        "Copy jobs":
            "Kopierjobs",
        "Copies in total":
            "Kopien zusammen",
        "Runs in total":
            "Runs zusammen",
        "{name} (extra copies for building)":
            "{name} (Zusatzkopien f\u00fcr den Bau)",
        "For: {liste}":
            "F\u00fcr: {liste}",
        "{n} original(s)":
            "{n} Original(e)",
        "just back from a job":
            "gerade aus einem Job zur\u00fcck",
        "EVE's blueprint list is up to an hour behind \u2013 the delivered job proves the original is yours.":
            "EVEs Blaupausen-Liste ist bis zu einer Stunde alt \u2013 der abgelieferte Job beweist, dass das Original dir geh\u00f6rt.",
        "Free again when the job finishes.":
            "Wieder frei, wenn der Job fertig ist.",
        "only copies \u2013 no original":
            "nur Kopien \u2013 kein Original",
        "You cannot copy from a copy.":
            "Aus einer Kopie kann man nicht kopieren.",
        "No original \u2013 the invention uses your own T1 copies, nothing is copied.":
            "Kein Original \u2013 die Invention nimmt deine eigenen T1-Kopien, kopiert wird nichts.",
        "you do not own it":
            "du hast es nicht",
        "This plan copies no T1 blueprints.":
            "Dieser Plan kopiert keine T1-Blaupausen.",
        "Lists every T2 blueprint copy this plan needs at the end: how many copies and runs, what you own and what is surplus.":
            "Listet jede T2-Blaupausen-Kopie, die dieser Plan am Ende braucht: wie viele Kopien und Runs, was du hast und was \u00fcbrig ist.",
        "What this plan needs at the end. Counted in runs, because your copies can have different run counts. Copies in running jobs are not counted.":
            "Was dieser Plan am Ende braucht. Gez\u00e4hlt wird in Runs, weil deine Kopien verschieden viele Runs haben k\u00f6nnen. Kopien in laufenden Jobs z\u00e4hlen nicht mit.",
        "Blueprint copy":
            "Blaupausen-Kopie",
        "Copies needed":
            "Kopien n\u00f6tig",
        "Runs per copy":
            "Runs je Kopie",
        "You own":
            "Du hast",
        "Click copies the name to the clipboard.":
            "Klick kopiert den Namen in die Zwischenablage.",
        "Own T2 BPC \u2013 the plan does not invent this one.":
            "Eigene T2-BPC \u2013 diese erfindet der Plan nicht.",
        "original (unlimited)":
            "Original (unbegrenzt)",
        "Not loaded \u2013 open the Blueprints tab once, then your blueprints are read from EVE.":
            "Nicht geladen \u2013 \u00f6ffne einmal den Blueprints-Reiter, dann werden deine Blaupausen aus EVE gelesen.",
        "In your hangars: {h}. From copy jobs: {j} \u2013 they count as yours right away.":
            "In deinen Hangars: {h}. Aus Kopierjobs: {j} \u2013 sie z\u00e4hlen sofort als deine.",
        "{n} item type(s) left a hangar without a job \u2013 they count for up to 65 min as handed to another character; if you sold or gave them away, they are missing":
            "{n} Posten haben einen Hangar ohne Job verlassen \u2013 sie z\u00e4hlen bis zu 65 min als an einen anderen Charakter \u00fcbergeben; hast du sie verkauft oder weggegeben, fehlen sie",
        "{r} \u00b7 {n} started": "{r} \u00b7 {n} begonnen",
        "{n} of these {r} runs have been started since.":
            "{n} von diesen {r} Runs sind seither gestartet.",
        "Reading your blueprints again and splitting the runs anew \u2026":
            "Blaupausen werden neu gelesen und die Runs neu verteilt \u2026",
        "Load automatically": "Automatisch laden",
        "Only with the button": "Nur mit dem Knopf",
        "Prices when a page opens": "Preise beim \u00d6ffnen einer Seite",
        "Automatic: Shopping list, Sell list and Order update fetch their prices when you open them or switch the hub. Only with the button: nothing is fetched on its own \u2013 the button \u201eLoad prices\u201c (Order update: \u201eCheck orders\u201c) comes first in the button row of each page, shows how old the prices are and blinks when they are missing, older than 5 minutes or from another hub.":
            'Automatisch: Shopping list, Sell list und Order update holen ihre Preise, wenn du sie öffnest oder den Hub wechselst. Nur mit dem Knopf: nichts wird von selbst geholt – der Knopf „Preise laden“ (Order update: „Orders prüfen“) steht auf jeder Seite zuerst in der Knopfzeile, zeigt das Alter der Preise und blinkt, wenn sie fehlen, älter als 5 Minuten sind oder zu einem anderen Hub gehören.',
        "Fetches the prices of this page now. Automatic loading is switched off in the settings.":
            "Holt jetzt die Preise dieser Seite. Das automatische Laden ist in den Einstellungen ausgeschaltet.",
        "not loaded yet": "noch nicht geladen",
        "no prices for {n} item(s) \u2013 press the button":
            "keine Preise f\u00fcr {n} Item(s) \u2013 Knopf dr\u00fccken",
        "No price loaded for this item yet \u2013 press \u201eLoad prices\u201c.":
            'Für dieses Item ist noch kein Preis geladen – drücke „Preise laden“.',
        "loaded for another hub": "f\u00fcr einen anderen Hub geladen",
        "loaded just now": "gerade geladen",
        "loaded {m} min ago": "vor {m} min geladen",
        "{n} bought item(s) \u2192 shopping list (quantity 1)":
            "{n} gekaufte(s) Item(s) \u2192 Einkaufsliste (Anzahl 1)",
        "{n} item(s) added to the shopping list (quantity 1), {k} already on it.":
            "{n} Item(s) zur Einkaufsliste hinzugef\u00fcgt (Anzahl 1), {k} standen schon drin.",
        "1 copy": "1 Kopie",
        "{k} copies": "{k} Kopien",
        "1 run": "1 Run",
        "{r} runs": "{r} Runs",
        "1 run too many": "1 Run zu viel",
        "1 run missing": "1 Run fehlt",
        "{n} runs too many":
            "{n} Runs zu viel",
        "{n} runs missing":
            "{n} Runs fehlen",
        "This plan needs no T2 copies.":
            "Dieser Plan braucht keine T2-Kopien.",
        "Copy list":
            "Liste kopieren",
        "Opens the list of end products, on every tab: quantity, ME/TE, cost and profit per unit.":
            "\u00d6ffnet die Liste der Endprodukte, auf jedem Reiter: Menge, ME/TE, Kosten und Gewinn je St\u00fcck.",
        "Every material of the plan: what you own, what is missing and what you build yourself.":
            "Jedes Material des Plans: was du hast, was fehlt und was du selbst baust.",
        "Create a shopping list":
            "Einkaufsliste erstellen",
        "Tick who may do what: End, Comp, React, Inv, Copy. Only ticked characters get jobs.":
            "Hake an, wer was darf: End, Comp, React, Inv, Copy. Nur angehakte Charaktere bekommen Jobs.",
        "Fine filters":
            "Feinfilter",
        "Open them only to tune a preset. Most important: \u201eMin profit/day\u201c = profit per unit \u00d7 daily volume.":
            "Nur \u00f6ffnen, um ein Preset nachzustellen. Am wichtigsten: \u201eMin profit/day\u201c = Gewinn je St\u00fcck \u00d7 Tagesvolumen.",
        "The list":
            "Die Liste",
        "Ranked by rating. \u201eTradability\u201c says how reliably an item trades daily on both sides; 60+ is ideal.":
            'Nach Bewertung sortiert. „Handelbar.“ sagt, wie verlässlich ein Item täglich auf beiden Seiten gehandelt wird; 60+ ist ideal.',
        "Nothing found?":
            "Nichts gefunden?",
        "This line counts the hits. Hover the \u24d8: it tells which filter removed how many items.":
            "Diese Zeile z\u00e4hlt die Treffer. Fahr \u00fcber das \u24d8: es sagt, welcher Filter wie viele Items entfernt hat.",
        "Into the shopping list":
            "In die Einkaufsliste",
        "Right-click an item \u2192 \u201e\u2192 Shopping list\u201c. Quantity and \u201eAdd to shopping list\u201c are on the right.":
            'Rechtsklick auf ein Item → „→ Einkaufswagen“. Menge und „In den Einkaufswagen“ stehen rechts.',
        "They set how far below its normal price an item must be and what it must earn per day when it recovers.":
            "Sie legen fest, wie weit ein Item unter seinem Normalpreis liegen muss und was es pro Tag bringen soll, wenn es sich erholt.",
        "Candidates to buy now and hold. The expected profit assumes the price returns to its normal level.":
            "Kandidaten zum Kaufen und Halten. Der erwartete Gewinn nimmt an, dass der Preis auf sein normales Niveau zur\u00fcckkehrt.",
        "Enter what hauling costs you per m\u00b3 and your cargo size. The profit is shown after freight.":
            "Trag ein, was dich der Transport je m\u00b3 kostet, und deine Laderaumgr\u00f6\u00dfe. Der Gewinn steht nach Fracht da.",
        "Sale type and strategy":
            "Verkaufsart und Strategie",
        "Sell order = higher price, with broker fee. Immediate = straight into buy orders. The strategy sets the filters.":
            "Sell-Order = h\u00f6herer Preis, mit Broker-Geb\u00fchr. Sofort = direkt in Kauf-Orders. Die Strategie setzt die Filter.",
        "Minimum margin, profit and demand at the destination. A strategy sets them all at once.":
            "Mindest-Marge, Gewinn und Nachfrage am Ziel. Eine Strategie setzt alle auf einmal.",
        "Loads the order books of the two hubs and compares them.":
            "L\u00e4dt die Orderb\u00fccher beider Hubs und vergleicht sie.",
        "Every row is an item to haul, with the profit after freight and fees.":
            "Jede Zeile ist ein Item zum Transportieren, mit dem Gewinn nach Fracht und Geb\u00fchren.",
        "All blueprints your linked characters own, with build cost, sale price and profit per unit.":
            "Alle Blaupausen deiner verkn\u00fcpften Charaktere, mit Baukosten, Verkaufspreis und Gewinn je St\u00fcck.",
        "Reads your blueprints from EVE. A blueprint in a running job shows \u201ein job\u201c and does not count as available.":
            "Liest deine Blaupausen aus EVE. Eine Blaupause in einem laufenden Job zeigt \u201ein job\u201c und z\u00e4hlt nicht als verf\u00fcgbar.",
        "Filters":
            "Filter",
        "Which kind of blueprint: end products, components, reactions, originals and copies.":
            "Welche Art von Blueprint: Endprodukte, Komponenten, Reaktionen, Originale und Kopien.",
        "The first two add blueprints: T2 you can invent, and ones you do not own. The other three hide some.":
            "Die ersten zwei zeigen mehr: T2, das du erfinden kannst, und was dir fehlt. Die anderen drei blenden aus.",
        "Click a column header to sort. Right-click a blueprint \u2192 \u201eNew build plan\u201c.":
            'Klick auf einen Spaltenkopf sortiert. Rechtsklick auf eine Blaupause → „Neuer Bauplan“.',
        "The places you build in. Their rigs, tax and system index count in every build plan.":
            "Die Orte, an denen du baust. Ihre Rigs, Steuer und ihr System-Index z\u00e4hlen in jedem Bauplan.",
        "Enter each place you build in once \u2013 it is then available in every build plan.":
            "Trag jeden Ort, an dem du baust, einmal ein \u2013 er steht dann in jedem Bauplan zur Wahl.",
        
        "Finds the real EVE structures in your assets and orders. Only then the material lying there counts in the build plan.":
            "Findet die echten EVE-Strukturen in deinen Assets und Orders. Erst dann z\u00e4hlt das Material dort im Bauplan.",
        "Which structure for which activity?":
            "Welche Struktur f\u00fcr welche T\u00e4tigkeit?",
        "Pick a structure per activity, or leave it on auto: then the best one per build plan is used.":
            "W\u00e4hle je T\u00e4tigkeit eine Struktur oder lass es auf Auto: dann gilt je Bauplan die beste.",
        "All linked characters: busy and free job slots, and every running job with its remaining time.":
            "Alle verkn\u00fcpften Charaktere: belegte und freie Job-Slots und jeder laufende Job mit seiner Restzeit.",
        "The tiles":
            "Die Kacheln",
        "Slots per activity over all characters, and what is ready to deliver. Click a tile to list those jobs.":
            "Slots je T\u00e4tigkeit \u00fcber alle Charaktere und was abholbereit ist. Ein Klick auf eine Kachel listet diese Jobs.",
        "One card per character":
            "Eine Karte je Charakter",
        "Its jobs: what they build and how long they still take. A finished job keeps its slot until you deliver it.":
            "Seine Jobs: was sie bauen und wie lange sie noch brauchen. Ein fertiger Job belegt seinen Slot, bis du ihn ablieferst.",
        "Switch off the characters you do not want to see here.":
            "Schalte die Charaktere aus, die du hier nicht sehen willst.",
        "Reads the jobs from EVE again.":
            "Liest die Jobs neu aus EVE.",
        "Where the material of your saved, frozen build plans is lying: one card per station or structure.":
            "Wo das Material deiner gespeicherten, eingefrorenen Baupl\u00e4ne liegt: eine Karte je Station oder Struktur.",
        "Which plans":
            "Welche Pl\u00e4ne",
        "Choose whose material is listed: saved, frozen plans that are not completed.":
            "W\u00e4hle, wessen Material gelistet wird: gespeicherte, eingefrorene Pl\u00e4ne, die nicht abgeschlossen sind.",
        "Locations, items and what is still missing, counted over the listed plans.":
            "Orte, Items und was noch fehlt, gez\u00e4hlt \u00fcber die gelisteten Pl\u00e4ne.",
        "The cards":
            "Die Karten",
        "Per item: which character or corp hangar has it, and in which container. EVE only uses the hangar of whoever starts the job.":
            "Je Item: welcher Charakter oder Corp-Hangar es hat und in welchem Container. EVE nimmt nur aus dem Hangar dessen, der den Job startet.",
        "Search":
            "Suche",
        "Type or paste item names, one per line. Finds any item, not only plan material.":
            "Tippe oder f\u00fcge Itemnamen ein, einen je Zeile. Findet jedes Item, nicht nur Plan-Material.",
        "Locations":
            "Orte",
        "Material at a location you switch off counts nowhere. \u201eOnly build structures (like plan)\u201c switches on exactly your linked structures.":
            'Material an einem ausgeschalteten Ort zählt nirgends. „Nur Baustrukturen (wie der Plan)“ schaltet genau deine verknüpften Strukturen ein.',
        "Everything really missing across all listed plans, for EVE's Multibuy. Only material your plans buy.":
            "Alles, was \u00fcber alle gelisteten Pl\u00e4ne wirklich fehlt, f\u00fcr EVEs Multibuy. Nur Material, das deine Pl\u00e4ne kaufen.",
        "A doctrine is a set of ship fits. This page shows how well your hub is stocked with them.":
            "Eine Doktrin ist ein Satz Schiffs-Fits. Diese Seite zeigt, wie gut dein Hub damit best\u00fcckt ist.",
        "Trade hub":
            "Handels-Hub",
        "Where your doctrines are sold and stock is measured. \u201eFetch market\u201c loads its orders.":
            'Wo deine Doktrinen verkauft werden und der Bestand gemessen wird. „Markt abrufen“ lädt die Orders dort.',
        "Rules":
            "Regeln",
        "What counts as buyable (up to Jita price plus this margin) and how many complete ships mean 100 %.":
            "Was als kaufbar z\u00e4hlt (bis Jita-Preis plus dieser Aufschlag) und wie viele komplette Schiffe 100 % bedeuten.",
        "Create a doctrine first, then add its ships inside it with \u201eAdd ship\u201c.":
            'Leg zuerst eine Doktrin an, dann füge darin mit „Schiff hinzufügen“ ihre Schiffe hinzu.',
        "The doctrine cards":
            "Die Doktrin-Karten",
        "Fill the hub: \u201eSelect\u201c, then \u201eBuildplan/Shopping\u201c. Finished ships for contracts: \u201eBuild complete ships\u201c.":
            "Hub auff\u00fcllen: \u201eAuswahl\u201c, dann \u201eBauplan/Einkauf\u201c. Fertige Schiffe f\u00fcr Contracts: \u201eGanze Schiffe bauen\u201c.",
        "Overview":
            "\u00dcbersicht",
        "One row per doctrine: stock %, build cost and profit for one complete set.":
            "Eine Zeile je Doktrin: Bestand in %, Baukosten und Gewinn f\u00fcr einen kompletten Satz.",
        "Everything you hold for trading: what you paid, what it sells for at your hub and what to do with it.":
            "Alles, was du zum Handeln h\u00e4ltst: was du bezahlt hast, was es an deinem Hub bringt und was damit zu tun ist.",
        
        "\u201eRefresh\u201c loads your data from EVE again. MoMa also does it by itself when the data is older than 30 minutes.":
            "\u201eAktualisieren\u201c l\u00e4dt deine Daten neu aus EVE. MoMa macht das auch selbst, wenn die Daten \u00e4lter als 30 Minuten sind.",
        "Cockpit":
            "Cockpit",
        "Look":
            "Aussehen",
        "Sci-fi":
            "Sci-Fi",
        "Classic (old look)":
            "Klassisch (altes Aussehen)",
        "How the cards, side bars and big numbers look. Classic: plain cards and numbers as before, without patterns, rings or animations. All buttons stay in the same place.":
            "Wie Karten, Seitenleisten und gro\u00dfe Zahlen aussehen. Klassisch: schlichte Karten und Zahlen wie bisher, ohne Muster, Ringe und Animationen. Alle Kn\u00f6pfe bleiben am selben Ort.",
        "Items in hangar":
            "Items im Hangar",
        "In sell orders":
            "In Sell-Orders",
        "In buy orders":
            "In Buy-Orders",
        "Fees":
            "Geb\u00fchren",
        "The ring shows where your ISK is. Drag to turn the rings, or click a small one: profit since your last start, 7 and 30 days, P/L.":
            "Der Ring zeigt, wo dein ISK steckt. Ziehen dreht die Ringe, ein Klick holt einen nach vorn: Gewinn seit Start, 7 und 30 Tage, P/L.",
        "\u201eStatus\u201c says what to do: sell, hold, no purchase price, or build material. The reason is in the cell's tooltip.":
            "\u201eStatus\u201c sagt, was zu tun ist: verkaufen, halten, kein Einkaufspreis oder Bau-Material. Der Grund steht im Tooltip der Zelle.",
        "Containers you exclude here do not count towards stock, signals or profit.":
            "Container, die du hier ausschlie\u00dft, z\u00e4hlen weder f\u00fcr Bestand noch f\u00fcr Signale oder Gewinn.",
        "Everything you want to buy: from Daytrade, Swing, build plans or added by hand.":
            "Alles, was du kaufen willst: aus Daytrade, Swing, Baupl\u00e4nen oder von Hand eingetragen.",
        "View":
            "Ansicht",
        "Actions":
            "Aktionen",
        "Paste from hangar":
            "Aus dem Hangar einf\u00fcgen",
        "Buy orders to adjust":
            "Kauf-Orders anpassen",
        "Sell orders to adjust":
            "Verkauf-Orders anpassen",
        "Shows or hides the column on the right. Hidden, the list uses the whole width.":
            "Zeigt oder versteckt die rechte Spalte. Versteckt nutzt die Liste die ganze Breite.",
        "Add an item":
            "Item hinzuf\u00fcgen",
        "Type any item name and a quantity, then \u201eAdd\u201c.":
            'Tippe einen Itemnamen und eine Menge, dann „Hinzufügen“.',
        "Copies the rows set to instant purchase for EVE's Multibuy. If none is left, it copies the build plan rows set to \u201eBuy order\u201c instead.":
            'Kopiert die Zeilen auf Sofortkauf für EVEs Multibuy. Ist keine mehr offen, kopiert er stattdessen die Bauplan-Zeilen auf „Buy-Order“.',
        "{n} row(s) set to \u201eBuy order\u201c \u2013 copied for instant purchase from sell orders instead":
            '{n} Zeile(n) auf „Buy-Order“ – stattdessen für den Sofortkauf aus Sell-Orders kopiert',
        "The build plan rows are set to \u201eBuy order\u201c. Clicking copies them as multibuy anyway \u2013 for buying right away from sell orders, in case you change your mind.":
            'Die Bauplan-Zeilen stehen auf „Buy-Order“. Ein Klick kopiert sie trotzdem als Multibuy – für den Sofortkauf aus Sell-Orders, falls du dich anders entscheidest.',
        "\u201eNext\u201c opens every open item in game one after the other and copies the buy order price. You place the order.":
            '„Weiter“ öffnet jedes offene Item nacheinander im Spiel und kopiert den Kauf-Order-Preis. Die Order setzt du.',
        "How much to buy":
            "Wie viel kaufen",
        "Build plan items: the quantity comes from the plan":
            "Bauplan-Items: die Menge kommt aus dem Plan",
        "Set share and days, e.g. 25 % of what sells in 5 days. \u201eSuggested quantity\u201c fills that in for every item of your trading list.":
            "Stell Anteil und Tage ein, z. B. 25 % vom Verkauf in 5 Tagen. \u201eVorgeschlagene Menge\u201c tr\u00e4gt das f\u00fcr deine Handelsliste ein.",
        "Select an item: \u201eHow much to buy\u201c on the right shows a buy order suggestion for it.":
            "W\u00e4hle ein Item: \u00fcber der Liste bekommst du daf\u00fcr einen Kauf-Order-Vorschlag.",
        "What you want to sell, with a sale price for each item. It fills from the portfolio: everything marked SELL there.":
            "Was du verkaufen willst, mit einem Verkaufspreis je Item. Sie f\u00fcllt sich aus dem Portfolio: alles, was dort auf SELL steht.",
        "On: the price that earns your target margin \u2013 or the market price when that is higher. Off: one tick under the best sell.":
            "An: der Preis, der deine Ziel-Marge bringt \u2013 oder der Marktpreis, wenn der h\u00f6her ist. Aus: ein Tick unter dem besten Sell.",
        "Copy prices to the game":
            "Preise ins Spiel kopieren",
        "Copies all prices. In EVE's sell window choose \u201eImport prices from clipboard (Decimal Point)\u201c \u2013 all are set at once.":
            "Kopiert alle Preise. W\u00e4hle in EVEs Verkaufsfenster \u201eImport prices from clipboard (Decimal Point)\u201c \u2013 alle werden auf einmal gesetzt.",
        "\u201eFill from portfolio\u201c rebuilds the list. \u201eHide active orders\u201c hides items this character is still buying.":
            '„Aus Portfolio füllen“ baut die Liste neu. „Aktive Orders ausblenden“ blendet Items aus, die dieser Charakter noch einkauft.',
        "Sell straight from the hangar":
            "Direkt aus dem Hangar verkaufen",
        "Paste a hangar selection (Ctrl+C in the inventory), then \u201eCopy undercut sell\u201c: one tick under the best sell at the active hub.":
            'Füge eine Hangar-Auswahl ein (Strg+C im Inventar), dann „Unterbietende Sell-Preise kopieren“: ein Tick unter dem besten Sell am aktiven Hub.',
        "Click a sale price in the list to copy just that one.":
            "Ein Klick auf einen Verkaufspreis in der Liste kopiert nur diesen.",
        "Shows which of your open orders were outbid or undercut and helps you reprice them quickly.":
            "Zeigt, welche deiner offenen Orders \u00fcber- oder unterboten wurden, und hilft dir, sie schnell neu zu bepreisen.",
        "Fetches your open orders and the market prices and marks where you were outbid or undercut. EVE caches orders up to ~20 min.":
            "Holt deine offenen Orders und die Marktpreise und markiert, wo du \u00fcber- oder unterboten wurdest. EVE puffert Orders bis ~20 min.",
        "Three lists":
            "Drei Listen",
        "Buy orders (outbid?), sell orders (undercut?) and orders running out \u2013 one tab each.":
            "Kauf-Orders (\u00fcberboten?), Verkaufs-Orders (unterboten?) und auslaufende Orders \u2013 je ein Reiter.",
        "Switch it on and \u201eNext\u201c appears: it opens every order that needs repricing in game and copies the new price. You paste it.":
            'Schalte ihn ein und „Weiter“ erscheint: es öffnet jede Order, die einen neuen Preis braucht, im Spiel und kopiert ihn. Einfügen machst du.',
        "A key for \u201eNext\u201c":
            'Eine Taste für „Weiter“',
        "Right-click \u201eNext\u201c \u2192 \u201eAssign a key \u2026\u201c. The key then presses \u201eNext\u201c even while MoMa is in the background, e.g. from inside the game.":
            'Rechtsklick auf „Weiter“ → „Taste zuweisen …“. Die Taste drückt dann „Weiter“, auch wenn MoMa im Hintergrund ist, z. B. aus dem Spiel heraus.',
        "Careful with that key":
            "Achtung bei dieser Taste",
        "While MoMa is running, the key belongs to MoMa alone \u2013 no other program reacts to it. Pick one you need nowhere else.":
            "Solange MoMa l\u00e4uft, geh\u00f6rt die Taste MoMa allein \u2013 kein anderes Programm reagiert darauf. Nimm eine, die du sonst nirgends brauchst.",
        "Skip if updated within":
            "\u00dcberspringen bei \u00c4nderung innerhalb von",
        "On: \u201eNext\u201c skips orders you repriced less than this long ago. Off: every flagged order is offered again.":
            'An: „Weiter“ überspringt Orders, die du vor kürzerer Zeit neu bepreist hast. Aus: jede markierte Order kommt wieder.',
        "Done orders":
            "Erledigte Orders",
        "Filled, expired and cancelled orders stay at the bottom of the list for this many days. 0 = off.":
            "Erf\u00fcllte, abgelaufene und abgebrochene Orders bleiben so viele Tage unten in der Liste. 0 = aus.",
        "Finds what is worth building: build cost against sale price for the blueprints that match your filters.":
            "Findet, was sich zu bauen lohnt: Baukosten gegen Verkaufspreis f\u00fcr die Blaupausen, die zu deinen Filtern passen.",
        "First: prices and recipes":
            "Zuerst: Preise und Rezepte",
        "The scanner needs a market scan of your hub and the recipes \u2013 both buttons are at the top.":
            "Der Scanner braucht einen Markt-Scan deines Hubs und die Rezepte \u2013 beide Kn\u00f6pfe sind oben.",
        "Pick a preset \u2013 it sets the fine filters. \u201eCapital mode\u201c shows only capital ships.":
            'Wähle ein Preset – es setzt die Feinfilter. „Capital-Modus“ zeigt nur Capital-Schiffe.',
        "Tech level, category, race, minimum margin and volume. Open them only to tune a preset.":
            "Tech-Stufe, Kategorie, Rasse, Mindest-Marge und Volumen. Nur \u00f6ffnen, um ein Preset nachzustellen.",
        "Calculates the list from the scanned prices and the recipes.":
            "Rechnet die Liste aus den gescannten Preisen und den Rezepten.",
        "Right-click an item \u2192 \u201eOpen build plan\u201c. A double-click opens its price history.":
            'Rechtsklick auf ein Item → „Bauplan öffnen“. Ein Doppelklick öffnet seinen Preisverlauf.',
        "How many runs of your own blueprints the material in your hangar allows \u2013 with the same stock rules as the build plan.":
            "Wie viele Runs deiner eigenen Blaupausen das Material in deinem Hangar hergibt \u2013 mit denselben Bestandsregeln wie der Bauplan.",
        "Reads blueprints and stock again. Material reserved by locked build plans does not count.":
            "Liest Blaupausen und Bestand neu. Material, das gesperrte Baupl\u00e4ne reserviert haben, z\u00e4hlt nicht.",
        "\u201eOnly buildable\u201c hides what your stock cannot build. The rest narrows to end products, components, reactions or profitable items.":
            '„Nur baubare“ blendet aus, was dein Bestand nicht bauen kann. Der Rest grenzt auf Endprodukte, Komponenten, Reaktionen oder Profitables ein.',
        "\u201eRuns\u201c = how often you can build it now. \u201eLimited by\u201c = the material that stops the next run. Right-click \u2192 \u201eOpen build plan\u201c.":
            '„Runs“ = wie oft du es jetzt bauen kannst. „Begrenzt durch“ = das Material, das den nächsten Run verhindert. Rechtsklick → „Bauplan öffnen“.',
        "Finds public contracts that sell items below their market value.":
            "Findet \u00f6ffentliche Vertr\u00e4ge, die Items unter ihrem Marktwert verkaufen.",
        "Where and at which value":
            "Wo und zu welchem Wert",
        "The contracts of this place's region are searched. Value at: the sell price (you list an order) or the buy price (sell instantly).":
            "Durchsucht werden die Vertr\u00e4ge der Region dieses Orts. Bewertet zum Sell-Preis (du stellst eine Order) oder zum Buy-Preis (sofort verkaufen).",
        "Fitted rigs":
            "Eingebaute Rigs",
        "On: rigs in a ship contract count as fitted and their value is deducted \u2013 rigs are destroyed on removal.":
            "An: Rigs in einem Schiffs-Vertrag gelten als eingebaut, ihr Wert wird abgezogen \u2013 Rigs gehen beim Ausbau kaputt.",
        "Values every contract at the prices of your last market scan. BPCs and items without a price count as 0.":
            "Bewertet jeden Vertrag mit den Preisen deines letzten Markt-Scans. BPCs und Items ohne Preis z\u00e4hlen als 0.",
        "Limits":
            "Grenzen",
        "Minimum price, how many contracts to check (newest first) and the minimum discount.":
            "Mindestpreis, wie viele Vertr\u00e4ge gepr\u00fcft werden (neueste zuerst) und der Mindest-Rabatt.",
        "Profit and discount against the market value. Right-click a deal to open it in game.":
            "Gewinn und Rabatt gegen\u00fcber dem Marktwert. Rechtsklick auf einen Deal \u00f6ffnet ihn im Spiel.",
        "Invention characters changed":
            "Invention-Charaktere ge\u00e4ndert",
        "Build plan order":
            "Reihenfolge der Baupl\u00e4ne",
        "\u201e{vorn}\u201c now stands before \u201e{hinten}\u201c. That plan has reserved its material, but a plan further up without a lock counts this material as free \u2013 its shopping list can come out too small ({n} material type(s) affected).":
            "\u201e{vorn}\u201c steht jetzt vor \u201e{hinten}\u201c. Der hat sein Material reserviert, aber ein Plan weiter vorn ohne Schloss z\u00e4hlt dieses Material als frei \u2013 seine Einkaufsliste kann dadurch zu klein ausfallen ({n} Materialien betroffen).",
        "Keep order":
            "So lassen",
        "Move back":
            "Zur\u00fcckstellen",
        "This build plan is frozen. It was calculated with a better invention skill than {name} has (\u00d7{neu} instead of \u00d7{ref}, {n} blueprint(s)).\n\nIf {name} runs invention jobs, fewer T2 copies come out than planned \u2013 datacores and decryptors can run short.\n\nApply the change anyway?":
            "Dieser Bauplan ist eingefroren. Er wurde mit einem besseren Invention-Skill gerechnet, als {name} hat (\u00d7{neu} statt \u00d7{ref}, {n} Blaupause(n)).\n\nWenn {name} Invention-Jobs f\u00e4hrt, kommen weniger T2-Kopien heraus als geplant \u2013 Datacores und Decryptoren k\u00f6nnen knapp werden.\n\n\u00c4nderung trotzdem \u00fcbernehmen?",
        "This build plan is frozen. With {name} ticked for invention the run planner calculates a lower success chance (\u00d7{neu} instead of \u00d7{ref}, {n} blueprint(s)) and plans more attempts than the shopping list bought \u2013 datacores and decryptors can run short.\n\nApply the change anyway?":
            "Dieser Bauplan ist eingefroren. Mit {name} als Invention-Charakter rechnet der Run planner eine niedrigere Erfolgschance (\u00d7{neu} statt \u00d7{ref}, {n} Blaupause(n)) und plant mehr Versuche, als die Einkaufsliste gekauft hat \u2013 Datacores und Decryptoren k\u00f6nnen knapp werden.\n\n\u00c4nderung trotzdem \u00fcbernehmen?",
        "as it was when the plan was frozen \u2013 the purchase list was built with it":
            "wie beim Einfrieren des Plans \u2013 damit wurde die Einkaufsliste gebaut",
        "<b>Skill bonus active: \xd7{mod}</b> on the base success chance \u2013 skills of <span style='color:{color}; font-size:15px; font-weight:800;'>{name}</span> ({via})":
            "<b>Skill-Bonus aktiv: \u00d7{mod}</b> auf die Basis-Erfolgschance \u2013 Skills von <span style='color:{color}; font-size:15px; font-weight:800;'>{name}</span> ({via})",
        '⚠ <b>No skill bonus included</b> (base SDE value) - tick „Inv“ for a character in the card „Build characters“ (Run planner, on the right) and press „Load skills“ for the real, higher success chance.':
            '⚠ <b>Kein Skill-Bonus eingerechnet</b> (Basis-SDE-Wert) - in der Karte „Bau-Charaktere“ (Runplaner, rechts) bei einem Charakter „Inv“ anhaken und „Skills laden“ drücken – dann zählt die echte, höhere Erfolgschance.',
        "attempts":
            "Versuche",
        "{n} attempts": "{n} Versuche",
        "{name} – {runs} runs · {prob} % base chance":
            "{name} – {runs} Runs · {prob} % Basis-Chance",
        "Interface size": "Oberflächen-Größe",
        "Scales the whole interface - text, tables, column widths and row heights together. Takes effect after a RESTART.\nIt is added ON TOP of your Windows display scaling: at 150 % in Windows plus 150 % here you end up at 225 %.":
            "Skaliert die ganze Oberfläche - Text, Tabellen, Spaltenbreiten und Zeilenhöhen gemeinsam. Wirkt nach einem NEUSTART.\nDer Faktor kommt ZUSÄTZLICH zur Windows-Skalierung: bei 150 % in Windows und 150 % hier landest du bei 225 %.",
        "The new interface size takes effect after you restart Eve MoMa.":
            "Die neue Oberflächen-Größe wirkt nach einem Neustart von Eve MoMa.",
        "Colour theme": "Farbwelt",
        "Jita sell": "Jita-Preis",
        "Hubs: ": "Hubs: ",
        "This build plan buys from several hubs. Each material is checked against the hub (or hubs) the plan actually buys it from - one column per hub shows how many units come from where. The prices come from the last hub scan of the build plan window, not from a fresh fetch.":
            "Dieser Bauplan kauft an mehreren Hubs ein. Jedes Material wird gegen den Hub (oder die Hubs) geprüft, an dem der Plan es tatsächlich kauft – eine Spalte je Hub zeigt, wie viele Stück von wo kommen. Die Preise stammen aus dem letzten Hub-Scan des Bauplan-Fensters, nicht aus einem frischen Abruf.",
        "from the build plan's hub scan ({n} hubs)":
            "aus dem Hub-Scan des Bauplans ({n} Hubs)",
        "Replaces the flat price of the shopping list with real order-book prices. This plan buys from several hubs, so the prices come from its last hub scan \u2013 the same data the plan itself calculated with.":
            "Ersetzt den flachen Materialpreis der Einkaufsliste durch echte Orderbuch-Preise. Dieser Plan kauft an mehreren Hubs ein, deshalb stammen die Preise aus seinem letzten Hub-Scan – denselben Daten, mit denen der Plan selbst gerechnet hat.",
        "no seller": "kein Anbieter",
        "no data": "keine Daten",
        "Sell price in Jita, no matter which hub is selected above. Jita is the game-wide reference. Useful when the selected hub has no offer for an item at all: that is an opportunity (you would be the only seller), but without Jita you would have no yardstick for the price.":
            "Verkaufspreis in Jita, unabhängig vom oben gewählten Hub. Jita ist die spielweite Richtschnur. Nützlich, wenn es am gewählten Hub für ein Item überhaupt kein Angebot gibt: das ist eine Chance (man wäre der einzige Anbieter), aber ohne Jita hätte man keinen Massstab für den Preis.",
        " \u00b7 \u26a0 no trade volume for this hub (region unknown) \u2013 compare with the Jita column":
            " \u00b7 \u26a0 kein Handelsvolumen für diesen Hub (Region unbekannt) – vergleiche mit der Jita-Spalte",
        "Caldari Blue (default)": "Caldari-Blau (Vorgabe)",
        "Graphite (neutral grey)": "Graphit (neutrales Grau)",
        "Daylight (light)": "Tageslicht (hell)",
        "Colours of the whole interface. Takes effect IMMEDIATELY.\nCaldari Blue is the default. Graphite drops the blue tint and mutes the accents further. Daylight is for a bright room - it inverts the interface to a light background.":
            "Farben der ganzen Oberfläche. Wirkt SOFORT.\nCaldari-Blau ist die Vorgabe. Graphit nimmt den Blaustich heraus und dämpft die Akzente weiter. Tageslicht ist für einen hellen Raum - es dreht die Oberfläche auf hellen Grund.",
        "No copying needed – get these relics →":
            "Kein Kopieren nötig – diese Relics besorgen →",
        "{name}: {n}": "{name}: {n}",
        "One relic is consumed per attempt.":
            "Je Versuch wird ein Relic verbraucht.",
        "How many invention jobs run at the same time – one relic each, one science slot each.\nLeft = 1 job (slow, 1 slot busy),\nright = all free science slots (as fast as possible).\nIt does NOT change how many blueprints you get – that depends on quantity and decryptor.":
            "Wie viele Invention-Jobs gleichzeitig laufen – je ein Relic, je ein Wissenschafts-Slot.\nLinks = 1 Job (langsam, 1 Slot belegt),\nrechts = alle freien Wissenschafts-Slots (so schnell wie möglich).\nEs ändert NICHT, wie viele Blaupausen herauskommen – das hängt an Menge und Decryptor.",
        "Invention attempts. Relics, datacores and decryptors are on the shopping list – one relic per attempt.":
            "Invention-Versuche. Relics, Datacores und Decryptoren stehen auf der Einkaufsliste – ein Relic je Versuch.",
        "Relic quality for this invention. One relic is CONSUMED per attempt and is on the shopping list. Default is the highest-yield quality (runs × chance) – compare relic market prices before switching.":
            "Relic-Qualität für diese Invention. Je Versuch wird EIN Relic VERBRAUCHT und steht auf der Einkaufsliste. Standard ist die ergiebigste Qualität (Runs × Chance) – vor dem Umschalten die Relic-Marktpreise vergleichen.",
        "Show or hide the details of this invention":
            "Details dieser Invention ein- oder ausblenden",
        "Skills \u00d7{mod}": "Skills \u00d7{mod}",
        "\u26A0 No skill bonus": "\u26A0 Kein Skill-Bonus",
        "\u2248{d} days":
            "\u2248{d} Tage",
        "{total} copy runs in total for {att} required attempts.\n{waves} job rounds one after another (each round {par} jobs in parallel).\nYou have to make the copies yourself first \u2013 with ONE original, copy jobs run one after another.":
            "{total} Kopie-Runs insgesamt f\u00fcr {att} n\u00f6tige Versuche.\n{waves} Job-Wellen nacheinander (je Welle {par} Jobs parallel).\nDie Kopien selbst musst du vorher ziehen \u2013 mit EINEM Original laufen Kopier-Jobs nacheinander.",
        "Material cost: only the base ME of this item \u2013 structure and rig ME apply on top and are the same for all decryptors.\nBuild time is for information only \u2013 \u201eAuto-Decryptor\u201c looks at total profit alone.\nInvention time is sequential with 1 free science slot; faster accordingly with more slots.":
            "Materialkosten: nur die Basis-ME dieses Items \u2013 Struktur- und Rig-ME wirken zus\u00e4tzlich und sind f\u00fcr alle Decryptoren gleich.\nBauzeit ist nur zur Info \u2013 \u201eAuto-Decryptor\u201c schaut ausschlie\u00dflich auf den Gesamtgewinn.\nInvention-Zeit gilt sequenziell bei 1 freiem Science-Slot; mit mehr Slots entsprechend schneller.",
        'ℹ No stock data yet – „Subtract assets“ must be on (Recipe structure tab, card „Build or buy?“).':
            'ℹ Noch keine Bestandsdaten – „Assets abziehen“ muss an sein (Reiter Rezept-Struktur, Karte „Bauen oder kaufen?“).',
        "{types} material types \u00b7 {buy} to buy \u00b7 {build} will be built \u00b7 {stock} covered from stock \u2713":
            "{types} Material-Typen \u00b7 {buy} zu kaufen \u00b7 {build} werden gebaut \u00b7 {stock} aus Bestand gedeckt \u2713",
        " \xb7 {n} of them from PASTED stock":
            " \u00b7 {n} davon aus EINGEF\u00dcGTEM Bestand",
        " \xb7 pasted stock present, but superseded (ESI data is fresher)":
            " \u00b7 Einf\u00fcgung vorhanden, aber abgel\u00f6st (ESI-Daten sind frischer)",
        'Tick characters in the card „Build characters“ on the right and press „Load skills“, then the run planner appears here.':
            'Rechts in der Karte „Bau-Charaktere“ Charaktere anhaken und „Skills laden“ drücken, dann erscheint hier der Runplaner.',
        "\u26a0 The Blueprints tab could not be built completely. Details are in fehler.log next to the application.":
            "\u26a0 Der Blueprints-Tab konnte nicht vollst\u00e4ndig aufgebaut werden. Einzelheiten stehen in fehler.log neben der Anwendung.",
        "\u2139 End product blueprint ({n}) still missing - normal if you create the T2 BPC via invention only AFTER planning.":
            "\u2139 Endprodukt-Blaupause ({n}) fehlt noch - normal, wenn du das T2-BPC erst NACH der Planung per Invention erzeugst.",
        "\u26a0 {n} item(s): your blueprint copies have too few runs for this plan:<br>":
            "\u26a0 {n} Item(s): deine Blaupausen-Kopien haben zu wenig Runs f\u00fcr diesen Plan:<br>",
        "Details in the Blueprints tab.":
            "Details im Blueprints-Tab.",
        "material rig":
            "Material-Rig",
        "Auto-choice by rig benefit for the items of THIS stage:\n":
            "Auto-Wahl nach Rig-Nutzen f\u00fcr die Items DIESER Stufe:\n",
        "\n\nAll level \u2013 no rig fits this item type, so the order decides. A capital rig, for instance, does NOT affect freighters (they count as Large Ship).":
            "\n\nAlle gleichauf \u2013 kein Rig passt auf diese Item-Art, also entscheidet die Reihenfolge. Ein Capital-Rig wirkt z. B. NICHT auf Freighter (die z\u00e4hlen als Large Ship).",
        "Rig CATEGORY of the items of this stage \u2013 NOT the rigs fitted to the structure (those are in the Structures tab).\nA material/time rig of the chosen structure only applies if it covers this category.\nFull ranking with classification: hover over the stage name on the left.":
            "Rig-KATEGORIE der Items dieser Stufe \u2013 NICHT die verbauten Rigs der Struktur (die stehen im Strukturen-Tab).\nEin Material-/Zeit-Rig der gew\u00e4hlten Struktur wirkt nur, wenn es diese Kategorie abdeckt.\nVolle Rangliste samt Einordnung: Maus \u00fcber den Stufennamen links.",
        "Planning uses {cap} slots (maximum per skills).\nIn game, at the last \u201eLoad skills\u201c{when} only {free} of them were free \u2013 the rest were busy.\nThis is DELIBERATELY ignored: by the time this stage comes up, those jobs are done. Previously a character with 0 free slots dropped out of the plan entirely and all the work landed on a single one.\nWhen opening a build plan the tool refreshes this state automatically if it is older than 10 minutes.":
            "Geplant wird mit {cap} Slots (Maximum laut Skills).\nIngame waren beim letzten \u201eSkills laden\u201c{when} nur {free} davon frei \u2013 der Rest lief gerade.\nDas wird BEWUSST ignoriert: bis diese Stufe drankommt, sind die Jobs fertig. Fr\u00fcher fiel ein Charakter mit 0 freien Slots ganz aus dem Plan, und die Arbeit landete auf einem einzigen.\nBeim \u00d6ffnen eines Bauplans zieht das Tool diesen Stand automatisch nach, wenn er \u00e4lter als 10 Minuten ist.",
        " on {d}":
            " am {d}",
        "More starts ({jobs}) than simultaneous slots ({cap}) \u2013 you start the surplus ones as soon as a slot frees up (next round). The stage time already includes this waiting.":
            "Mehr Starts ({jobs}) als gleichzeitige Slots ({cap}) \u2013 die \u00fcberz\u00e4hligen startest du nach, sobald ein Slot frei wird (n\u00e4chste Welle). Die Stufenzeit enth\u00e4lt diese Wartezeit bereits.",
        "\n({cap} = FREE slots at the last \u201eLoad skills\u201c, maximum {max} per skills.)":
            "\n({cap} = FREIE Slots vom letzten \u201eSkills laden\u201c, maximal {max} laut Skills.)",
        "{n} units surplus in total for this item (reaction batch size) - split here proportionally by runs.":
            "{n} Stk. \u00dcberschuss insgesamt f\u00fcr dieses Item (Reaktions-Chargengr\u00f6\u00dfe) - hier anteilig nach Runs aufgeteilt.",
        "Still to run: {open}. ESI already sees {seen} of {need} runs for THIS plan (delivered or in the build pipeline) - at full count the row disappears by itself; nothing is lost.":
            "Noch zu fahren: {open} Runs. ESI sieht bereits {seen} von {need} f\u00fcr DIESEN Plan (geliefert oder in der Bauschleife) \u2013 bei Vollstand verschwindet die Zeile von selbst; es geht nichts verloren.",
        "\u2705 DONE per ESI at {name} ({who}) - only DELIVER in game now. It can then take up to 1 h until ESI updates the stock (CCP cache).":
            "\u2705 FERTIG laut ESI bei {name} ({who}) - nur noch ingame ABLIEFERN. Danach kann es bis zu 1 h dauern, bis ESI den Bestand aktualisiert (CCP-Cache).",
        "{n} blueprints with {r} runs each.":
            "{n} Blaupausen mit je {r} Runs.",
        "{n} blueprint with {r} runs.":
            "{n} Blaupause mit {r} Runs.",
        "\nClick copies {r} \u2013 paste it into the \u201eRuns\u201c field in game (Ctrl+V).":
            "\nKlick kopiert {r} \u2013 ingame ins Feld \u201eRuns\u201c einf\u00fcgen (Strg+V).",
        "Buildable items the plan DELIBERATELY does not build: either buying at the current hub is cheaper than building (then they are on the shopping list), or your stock (incl. pipeline) covers the need. If an item you expected is missing here, THAT is the answer - not the plan forgetting it.":
            "Baubare Items, die der Plan BEWUSST nicht baut: entweder ist Kaufen am aktuellen Hub billiger als Selberbauen (dann stehen sie auf der Einkaufsliste), oder dein Bestand (inkl. Pipeline) deckt den Bedarf. Fehlt hier ein Item, das du erwartet hast, ist DAS die Antwort - nicht ein Vergessen des Plans.",
        "\u2026 and {n} more":
            "\u2026 und {n} weitere",
        "One run yields {n} units \u2013 less is not possible. Arrow up/down = one whole run more/less; typed values in between are rounded up.":
            "Ein Run liefert {n} St\u00fcck \u2013 weniger geht nicht. Pfeil hoch/runter = ein ganzer Run mehr/weniger; getippte Zwischenwerte werden aufgerundet.",
        "Material efficiency of the FINAL product only (usually T2 \u2013 often 0 % as long as the BPC from invention has not been researched separately).":
            "Material-Effizienz NUR des Endprodukts (meist T2 \u2013 oft 0 %, solange die BPC aus Invention noch nicht extra erforscht ist).",
        "Material efficiency of this final product's blueprint (T1: your research level, 0\u201310 %).":
            "Material-Effizienz der Blaupause dieses Endprodukts (T1: dein Forschungsstand, 0\u201310 %).",
        "Time efficiency of this final product's blueprint (T1: your research level, 0\u201320 %).":
            "Zeit-Effizienz der Blaupause dieses Endprodukts (T1: dein Forschungsstand, 0\u201320 %).",
        "Frozen stock":
            "Einfrier-Bestand",
        'The live state is not there yet – please enable „Subtract assets“ first and wait for the fetch.':
            'Der Live-Stand fehlt noch – bitte zuerst „Assets abziehen“ aktivieren und den Abruf abwarten.',
        "The frozen stock already matches the current live state exactly \u2013 there is nothing to change.\n\n(That is why nothing changes in the build plan either.)":
            "Der eingefrorene Bestand entspricht bereits exakt dem aktuellen Live-Stand \u2013 es gibt nichts zu \u00e4ndern.\n\n(Deshalb \u00e4ndert sich im Bauplan auch nichts.)",
        "Reset frozen stock":
            "Einfrier-Bestand neu setzen",
        "{n} position(s) change ({down} less, {up} more, {gone} to 0):\n\n{lines}\n\nPurchase prices and job-cost basis stay from the freeze day.\nCareful: whatever drops to 0 here is planned as TO BUY again afterwards.":
            "{n} Position(en) \u00e4ndern sich ({down} weniger, {up} mehr, {gone} auf 0):\n\n{lines}\n\nEinkaufspreise und Jobkosten-Basis bleiben vom Einfrier-Tag.\nAchtung: was hier auf 0 f\u00e4llt, plant der Bauplan danach wieder als ZU KAUFEN ein.",
        "Frozen stock reset on {when} \u2013 {n} position(s) changed ({down} less, {up} more, {gone} to 0). Prices still from the freeze day. Don't forget: \u201eSave build plan\u201c.":
            "Einfrier-Bestand am {when} neu gesetzt \u2013 {n} Position(en) ge\u00e4ndert ({down} weniger, {up} mehr, {gone} auf 0). Preise weiterhin vom Einfrier-Tag. Nicht vergessen: \u201eBauplan speichern\u201c.",
        "Who sells the final product? Determines sales tax and broker fee \u2013 with thin margins the biggest lever of all.\n\u2b50 = lowest total fee, preset for NEW build plans.\n\u201e\u2014 global \u2014\u201c takes the values from the settings (behaviour as before).\nThe choice is saved with the build plan and freezes with it \u2013 otherwise the target price is off later.\nFill the list: Settings \u2192 \u201e Find best character automatically\u201c.":
            "Wer verkauft das Endprodukt? Bestimmt Sales Tax und Broker Fee \u2013 bei d\u00fcnnen Margen der gr\u00f6\u00dfte Hebel \u00fcberhaupt.\n\u2b50 = niedrigste Gesamtgeb\u00fchr, wird bei NEUEN Baupl\u00e4nen vorbelegt.\n\u201e\u2014 global \u2014\u201c nimmt die Werte aus den Einstellungen (Verhalten wie bisher).\nDie Auswahl wird mit dem Bauplan gespeichert und friert beim Einfrieren mit \u2013 sonst stimmt der Zielpreis sp\u00e4ter nicht mehr.\nListe f\u00fcllen: Einstellungen \u2192 \u201e Besten Charakter automatisch finden\u201c.",
        "\n\n\u26a0 NO character data loaded yet \u2013 the global fee rate from the settings applies. Click \u201e Find best character automatically\u201c once, then all characters with their total fee appear here.":
            "\n\n\u26a0 NOCH KEINE Charakterdaten geladen \u2013 es gilt der globale Geb\u00fchrensatz aus den Einstellungen. Einmal \u201e Besten Charakter automatisch finden\u201c klicken, dann stehen hier alle Charaktere mit ihrer Gesamtgeb\u00fchr.",
        "1. Tick = you started the job in game (only for your overview). "
        "Without a job in ESI it is removed after 30 minutes.\n"
        "2. Blue dot = ESI has detected the job.\n"
        "3. Green dot = ESI confirms the job is finished \u2013 "
        "the tick is then set for you.":
            "1. Haken = du hast den Job im Spiel gestartet (nur f\u00fcr deine "
            "\u00dcbersicht). "
            "Ohne Job bei ESI ist er nach 30 Minuten wieder weg.\n"
            "2. Blauer Punkt = ESI hat den Bauauftrag erkannt.\n"
            "3. Gr\u00fcner Punkt = ESI best\u00e4tigt den Bauabschluss \u2013 "
            "der Haken kommt dann von selbst.",
        "Open {name} with the arrow and tick the lines below \u2013 {offen} "
        "of {n} are still open. This line can only be ticked once all of "
        "them have a tick or an ESI dot.":
            "Klapp {name} mit dem Pfeil auf und hake die Zeilen darunter ab "
            "\u2013 {offen} von {n} sind noch offen. Diese Zeile l\u00e4sst sich "
            "erst abhaken, wenn alle einen Haken oder einen ESI-Punkt haben.",
        "Use what you have, even if buying would be cheaper":
            "Vorhandenes verbauen, auch wenn Kauf billiger w\u00e4re",
        "Expand/collapse all levels in the recipe structure.":
            "Alle Ebenen in der Rezept-Struktur auf-/zuklappen.",
        "\u229f Collapse all":
            "\u229f Alles zu",
        "\u229e Expand all":
            "\u229e Alles auf",
        "Reactions often automatically produce more than exactly needed (fixed batch size) - shows how much is left over that you can keep for the next build plan instead of wasting it.":
            "Bei Reaktionen entsteht oft automatisch mehr als exakt gebraucht (feste Chargen-Gr\u00f6\u00dfe) - zeigt, wie viel \u00fcbrig bleibt, das du f\u00fcr den n\u00e4chsten Bauplan aufheben kannst statt es zu verschwenden.",
        "Reaction stage (stage 1 \u2192 goes into a further reaction, stage 2 \u2192 goes into the build) + material type (Composite/Intermediate/...). The material type matches the checkbox under \u201eMy blueprints\u201c in the recipe structure tab. No tick there = bought instead of built.":
            "Stufe der Reaktion (Stufe 1 \u2192 geht in weitere Reaktion, Stufe 2 \u2192 geht in den Bau) + Materialtyp (Composite/Intermediate/...). Der Materialtyp entspricht der Checkbox unter \u201eMeine Blueprints\u201c im Rezept-Struktur-Tab. Kein H\u00e4kchen dort = wird gekauft statt gebaut.",
        "\u26a0 {n} blacklist line(s) match NO item in the plan \u2013 check the spelling: ":
            "\u26a0 {n} Blacklist-Zeile(n) passen zu KEINEM Item im Plan \u2013 Schreibweise pr\u00fcfen: ",
        "\u26a0 {n} item(s) hidden by the blacklist: ":
            "\u26a0 {n} Item(e) durch die Blacklist ausgeblendet: ",
        "Material efficiency of the FINAL product only.":
            "Material-Effizienz NUR des Endprodukts.",
        "Own slot (science) - blocks no build/reaction slots. Can be scheduled first/in parallel.":
            "Eigener Slot (Wissenschaft) - blockiert keine Bau-/Reaktions-Slots. Kann zuerst/parallel eingeplant werden.",
        "Attempts (column \u201eRuns\u201c) \xb7 required successes (column \u201eUnits\u201c) - details/decryptor choice in the Invention tab.":
            "Versuche (Spalte \u201eRuns\u201c) \u00b7 ben\u00f6tigte Erfolge (Spalte \u201eSt\u00fcck\u201c) - Details/Decryptor-Wahl im Invention-Tab.",
        "Sale price = MEDIAN of public contracts across all of New Eden (Tools \u2192 \u201eLoad contract prices\u201c).\n":
            "Verkaufspreis = MEDIAN der \u00f6ffentlichen Contracts in ganz New Eden (Werkzeuge \u2192 \u201eContract-Preise laden\u201c).\n",
        "{n} contract(s)":
            "{n} Contract(s)",
        ", {n} of them derived from bundles":
            ", davon {n} aus Bundles abgeleitet",
        " \u00b7 mean: {v}":
            " \u00b7 Mittelwert: {v}",
        " \u00b7 range: {lo} \u2013 {hi}":
            " \u00b7 Spanne: {lo} \u2013 {hi}",
        "\n\nMedian instead of mean: a few fantasy prices distort the mean, not the median. ESI does not see alliance-internal contracts.":
            "\n\nMedian statt Mittelwert: einzelne Fantasie-Preise verziehen den Mittelwert, den Median nicht. Allianz-interne Contracts sieht ESI nicht.",
        "BEFORE fees \u00b7 = {v} / unit":
            "VOR Geb\u00fchren \u00b7 = {v} / Stk",
        "This card shows the profit BEFORE sales tax and broker fee \u2013 relevant when selling via contract or directly to players.\n\n{raw}  (before fees)\n\u2212 {fees}  fees ({pct} % on {gross})\n= {prof}  \u2192 card \u201eTotal profit\u201c":
            "Diese Karte zeigt den Gewinn VOR Sales Tax und Broker Fee \u2013 relevant beim Verkauf per Contract oder direkt an Spieler.\n\n{raw}  (vor Geb\u00fchren)\n\u2212 {fees}  Geb\u00fchren ({pct} % auf {gross})\n= {prof}  \u2192 Karte \u201eGewinn gesamt\u201c",
        "\n\nThe fees eat {pct} % of your raw profit.":
            "\n\nDie Geb\u00fchren fressen {pct} % deines Rohgewinns.",
        "Profit WITHOUT sales tax + broker fee ({tax}% + {broker}% = {sum}% saved) - relevant if you sell/trade via contract or deal directly with other players instead of via the market.\nSale proceeds: {gross}\n\u2212 Build cost: \u2212{total}\n\u2212 Transport: \u2212{transport}\n= Raw profit: {raw}":
            "Gewinn OHNE Sales Tax + Broker Fee ({tax}% + {broker}% = {sum}% gespart) - relevant, wenn du per Contract verkaufst/tauschst oder direkt mit anderen Spielern handelst statt \u00fcber den Markt.\nVerkaufserl\u00f6s: {gross}\n\u2212 Baukosten: \u2212{total}\n\u2212 Transport: \u2212{transport}\n= Rohgewinn: {raw}",
        "No hangar stock is counted":
            "Kein Lagerbestand wird gez\u00e4hlt",
        "None of your build structures is linked to a real EVE structure.\n\nIn the \u201eBuild structures only\u201c scope, therefore NO hangar stock is counted at all \u2013 only running and finished jobs. The build costs are too high because of this.\n\nFix: Structures tab \u2192 \u201e Find locations and link all\u201c.\nImmediate workaround: set the stock scope here on the right to \u201e Everywhere\u201c.":
            "Keine deiner Bau-Strukturen ist mit einer echten EVE-Struktur verkn\u00fcpft.\n\nIm Scope \u201eNur Bau-Strukturen\u201c wird deshalb GAR KEIN Lagerbestand gez\u00e4hlt \u2013 nur laufende und fertige Jobs. Die Baukosten sind dadurch zu hoch.\n\nAbhilfe: Strukturen-Tab \u2192 \u201e Orte finden und alle verkn\u00fcpfen\u201c.\nSofort-Workaround: Bestands-Scope hier rechts auf \u201e \u00dcberall\u201c stellen.",
        "\u26a0 Assets/jobs partly not loadable ({who}) \u2013 the plan calculates without this stock. Try again later (tick off/on); the REASON per character is in fehler.log.":
            "\u26a0 Assets/Jobs teilweise nicht ladbar ({who}) \u2013 der Plan rechnet ohne diese Best\u00e4nde. Sp\u00e4ter erneut versuchen (H\u00e4kchen aus/an); der GRUND je Charakter steht in fehler.log.",
        "\u26a0 Assets loaded incompletely":
            "\u26a0 Assets unvollst\u00e4ndig geladen",
        "Plan frozen \u2013 the quantity belongs to the frozen plan. To change it, unfreeze first (button \u201ePlan frozen \u2026\u201c at the top).":
            "Plan eingefroren \u2013 die Menge geh\u00f6rt zum eingefrorenen Plan. Zum \u00c4ndern erst das Einfrieren aufheben (Knopf \u201ePlan eingefroren \u2026\u201c oben).",
        "Frozen: recipe structure, quantities and run planner are fixed from now on, progress is ticked off automatically from your ESI jobs. Only the sale price of the final product stays live. Tip: save the plan, then this survives a restart too.":
            "Eingefroren: Rezept-Struktur, Mengen und Runplaner stehen ab jetzt fest, Fortschritt wird aus deinen ESI-Jobs automatisch abgehakt. Nur der Verkaufspreis des Endprodukts bleibt live. Tipp: Plan speichern, dann bleibt das auch nach einem Neustart erhalten.",
        "Frozen \u2013 SAVE the plan, or it is lost on closing!":
            "Eingefroren \u2013 Plan noch SPEICHERN, sonst geht's beim Schlie\u00dfen verloren!",
        "Add to blacklist":
            "Auf die Blacklist",
        "\u21a9 Remove from blacklist":
            "\u21a9 Von der Blacklist nehmen",
        "Cargo per trip in m\u00b3 \u2013 ~350'000 m\u00b3 = 1 jump freighter. 0 = unlimited (no warning/trips).":
            "Frachtraum pro Fahrt in m\u00b3 \u2013 ~350'000 m\u00b3 = 1 Jumpfrachter. 0 = unbegrenzt (keine Warnung/Fahrten).",
        "ON: the freight service rate (ISK/m\u00b3) is added to the purchase price of every material \u2013 the plan then decides \u201ebuy or build\u201c with the LANDED price instead of the hub price. Bulky material becomes less attractive, compact material more.\nThe freight cost is then inside \u201eBuild cost/unit\u201c and is NOT deducted twice.\nOFF: decision purely by hub price, freight cost deducted from profit only at the end (old behaviour).\nA flat amount for your own trip goes into \u201eExtra cost\u201c.":
            'AN: der Frachtdienst-Satz (ISK/m³) wird auf den Kaufpreis jedes Materials aufgeschlagen – der Plan entscheidet „kaufen oder selbst bauen“ dann mit dem LANDEPREIS statt dem Hub-Preis. Sperriges Material wird dadurch unattraktiver, kompaktes attraktiver.\nDie Frachtkosten stecken dann in „Baukosten/Stk“ und werden NICHT doppelt abgezogen.\nAUS: Entscheidung rein nach Hub-Preis, Frachtkosten erst am Ende vom Gewinn abgezogen (altes Verhalten).\nEin Pauschalbetrag für deine eigene Fahrt gehört in „Zusatzkosten“.',
        "A build plan named \u201e{name}\u201c already exists. Overwrite the existing one or create a new one next to it?":
            "Ein Bauplan namens \u201e{name}\u201c existiert schon. Bestehenden \u00fcberschreiben oder einen neuen daneben anlegen?",
        "Overwrite":
            "\u00dcberschreiben",
        "Create new":
            "Neu anlegen",
        "Cancel":
            "Abbrechen",
        # STUFE C, TEIL 2 (24.09.2026): einmal fragen, wem ein Job gehoert.
        "{n} job(s) not assigned \u2013 assign":
            "{n} Job(s) nicht zugeordnet \u2013 zuordnen",
        "ESI does not say which build plan a job belongs to. For these jobs more than one saved plan builds the same item, so the tool does not guess: they currently count for no plan at all, which makes your shopping list too big. Answer once \u2013 the answer is stored with the job and you will not be asked again.":
            "ESI sagt nicht, zu welchem Bauplan ein Job geh\u00f6rt. Bei diesen Jobs bauen mehrere gespeicherte Pl\u00e4ne dasselbe Item, deshalb r\u00e4t das Werkzeug nicht: sie z\u00e4hlen zurzeit f\u00fcr gar keinen Plan, und deine Einkaufsliste bleibt zu gro\u00df. Einmal antworten \u2013 die Antwort h\u00e4ngt danach am Job, gefragt wird nicht wieder.",
        "Which build plan do these jobs belong to?":
            "Zu welchem Bauplan geh\u00f6ren diese Jobs?",
        "More than one of your saved build plans builds these items, so the tool cannot tell whose job it was. Until you answer, they count for no plan \u2013 your shopping list stays bigger than it needs to be.":
            "Mehrere deiner gespeicherten Baupl\u00e4ne bauen diese Items, deshalb l\u00e4sst sich nicht sagen, wessen Job es war. Solange du nicht antwortest, z\u00e4hlen sie f\u00fcr keinen Plan \u2013 deine Einkaufsliste bleibt gr\u00f6\u00dfer als n\u00f6tig.",
        "Delivered":
            "Geliefert",
        "Belongs to":
            "Geh\u00f6rt zu",
        "None of these":
            "Zu keinem davon",
        "Save assignment":
            "Zuordnung speichern",
        "{n} job(s) assigned.":
            "{n} Job(s) zugeordnet.",
        # JOB-ZUORDNUNGEN UMHAENGEN (emm427)
        "Job assignments":
            "Job-Zuordnungen",
        "Which industry jobs count for this plan – and move a job to "
        "another plan if it was built for that one.":
            "Welche Industrie-Jobs für diesen Plan zählen – und einen Job "
            "einem anderen Plan geben, wenn er für den gebaut wurde.",
        "Industry jobs of this plan, and jobs of its items that belong to "
        "another open plan. Pick another plan if a job was built for it – "
        "the plan that gets it counts the runs as built.":
            "Industrie-Jobs dieses Plans und Jobs seiner Items, die einem "
            "anderen offenen Plan gehören. Wähle einen anderen Plan, wenn ein "
            "Job für ihn gebaut wurde – der Plan, der ihn bekommt, zählt die "
            "Runs als gebaut.",
        "Assigned by":
            "Zugeordnet durch",
        "copy button":
            "Kopier-Knopf",
        "only plan":
            "einziger Plan",
        "build priority":
            "Bau-Priorität",
        "you":
            "dich",
        "reservation":
            "Reservierung",
        "run count":
            "Run-Zahl",
        "No industry job is assigned to this plan yet.":
            "Diesem Plan ist noch kein Industrie-Job zugeordnet.",
        # STUFEN-STATUS (emm433)
        "Ready to deliver":
            "Bereit zum Ausliefern",
        "Completed":
            "Erledigt",
        # HAKEN OHNE BELEG HALTEN MATERIAL FEST (emm753)
        "⚠ {k} ticked position(s) without ESI proof ({items}) "
        "– their ingredients stay reserved for this plan. "
        "Misclick? Untick the line. Really built? Assign the job "
        "(Job assignments) or finish the plan with „Done“.":
            '⚠ {k} abgehakte Position(en) ohne ESI-Beleg ({items}) – ihre Zutaten bleiben für diesen Plan reserviert. Verklickt? Haken lösen. Wirklich gebaut? Job zuordnen (Job assignments) oder den Plan mit „Fertig“ abschließen.',
        "and {n} more":
            "und {n} weitere",
        # TEILGESTARTETE ZEILE (emm756)
        "{r} · {n} running":
            "{r} · {n} laufen",
        # BESTANDSDECKUNG SICHTBAR (emm758)
        " · {n} from stock":
            " · {n} aus Bestand",
        "{n} run(s) of this item are in build right "
        "now (tracked via ESI) – only the {r} "
        "shown here are still open. The blue dot "
        "appears when nothing of the line is open "
        "any more.":
            "{n} Run(s) dieses Items sind gerade in der Bauschleife "
            "(von ESI getrackt) – offen sind nur noch die {r} hier. "
            "Der blaue Punkt kommt, sobald an der Zeile nichts mehr "
            "offen ist.",
        "Click copies {name} – search for it in the "
        "industry window.":
            "Klick kopiert {name} – im Industrie-Fenster danach suchen.",
        "ESI: this job is delivered.":
            "ESI: dieser Job ist abgeliefert.",
        # ENDE ALS ZUTAT EINES ANDEREN ENDES (emm432)
        "also end product: {n}":
            "davon Endprodukt: {n}",
        "This end product is also an ingredient of another "
        "end product in the bundle, so it is built in this "
        "earlier stage. {n} of it stay as end product, the "
        "rest goes into the other end products.":
            "Dieses Endprodukt ist auch Zutat eines anderen Endprodukts im "
            "Bündel und wird deshalb in dieser früheren Stufe gebaut. {n} "
            "davon bleiben Endprodukt, der Rest geht in die anderen "
            "Endprodukte.",
        # INVENTION-VERBRAUCH AUS ESI (emm431)
        "{n} used by started invention jobs":
            "{n} von gestarteten Invention-Jobs verbraucht",
        "ESI shows invention jobs of this plan started after it was "
        "frozen - they have already used {n} of this. It no longer "
        "counts as needed and is not on the shopping list.":
            "ESI zeigt Invention-Jobs dieses Plans, die nach dem Einfrieren "
            "gestartet wurden - sie haben davon schon {n} verbraucht. Das "
            "zählt nicht mehr als Bedarf und steht nicht auf der "
            "Einkaufsliste.",
        # JOB-FRAGE: VORSCHLAG NACH RUN-ZAHL (emm429)
        "{n} runs open":
            "{n} Runs offen",
        "Suggested: this plan has exactly as many runs of the item "
        "open as the job has.":
            "Vorschlag: dieser Plan hat genau so viele Runs des Items offen, "
            "wie der Job hat.",
        # VERKAUFSPREIS AUF DER PLAN-KARTE ANKLICKBAR (Nutzer 25.09.2026;
        # seit 26.09.2026 ein Knopf, s. "Sell {sell}").
        "Sale price {price} for {name} copied \u2013 that is the price at which THIS build plan reaches your target margin after fees. The market may pay more or less.":
            "Verkaufspreis {price} f\u00fcr {name} kopiert \u2013 das ist der Preis, bei dem DIESER Bauplan nach Geb\u00fchren deine Ziel-Marge erreicht. Der Markt zahlt vielleicht mehr oder weniger.",
        # DIE ZAHL HIESS "LIVE" UND WAR ES NICHT (25.09.2026).
        "\u26a0 counted {da} \u2013 {fehlt} missing for the remaining runs":
            "\u26a0 gerechnet mit {da} \u2013 {fehlt} fehlen f\u00fcr die restlichen Runs",
        "really in the hangar: {n}":
            "wirklich im Hangar: {n}",
        # KURZERKLAERUNG AN JEDER DETAIL-ZEILE (Nutzer 25.09.2026).
        "Value of all materials in the plan \u2013 bought plus taken from stock, without the freight markup.":
            "Wert aller Materialien des Plans \u2013 gekauft plus aus dem Bestand genommen, ohne Frachtaufschlag.",
        "Freight for the shopping list, at your ISK/m\u00b3 rate.":
            "Fracht f\u00fcr die Einkaufsliste, zu deinem ISK/m\u00b3-Satz.",
        "Installation fees for all jobs: system cost index, structure tax and SCC surcharge.":
            "Anmeldegeb\u00fchren aller Jobs: System-Index, Struktur-Steuer und SCC-Zuschlag.",
        "Material from your own hangar, valued at what replacing it would cost.":
            "Material aus dem eigenen Hangar, bewertet mit dem, was Ersatz kosten w\u00fcrde.",
        "Everything above added up \u2013 what this build costs you.":
            "Alles dar\u00fcber zusammengez\u00e4hlt \u2013 was dich dieser Bau kostet.",
        "Total build cost divided by the quantity.":
            "Gesamte Baukosten geteilt durch die St\u00fcckzahl.",
        "What you still have to BUY, at Jita sell prices \u2013 your stock is not in here.":
            "Was du noch KAUFEN musst, zu Jita-Sell-Preisen \u2013 dein Bestand steckt nicht darin.",
        "The shopping list divided by the quantity.":
            "Die Einkaufsliste geteilt durch die St\u00fcckzahl.",
        "Price per unit at your sell hub \u2013 the basis of this whole calculation.":
            "Preis je St\u00fcck an deinem Verkaufs-Hub \u2013 die Grundlage dieser ganzen Rechnung.",
        "Sale price \u00d7 quantity, before any fees.":
            "Verkaufspreis \u00d7 St\u00fcckzahl, vor allen Geb\u00fchren.",
        "Sales tax and broker fee of the selling character at that hub.":
            "Verkaufssteuer und Broker-Geb\u00fchr des Verkaufs-Charakters an diesem Hub.",
        "The total build cost from the left column.":
            "Die gesamten Baukosten aus der linken Spalte.",
        "Flat fee for hauling it yourself \u2013 charged once per plan.":
            "Pauschale f\u00fcrs Selberfahren \u2013 einmal je Plan berechnet.",
        "Your own flat extra \u2013 contracts, courier, whatever you enter.":
            "Dein eigener Aufschlag \u2013 Contracts, Kurier, was immer du eintr\u00e4gst.",
        "What is left after fees, build cost, trip and extras.":
            "Was nach Geb\u00fchren, Baukosten, Fahrt und Zusatzkosten \u00fcbrig bleibt.",
        "Profit divided by the quantity.":
            "Gewinn geteilt durch die St\u00fcckzahl.",
        "Reprocessing tax":
            "Reprocessing-Steuer",
        "Reprocessing tax of the structure on the value of the reprocessed output. It already shrinks the ore saving, so it is PART of the material row - shown here, not deducted again. The reprocessing credit (way A) is already net of this tax.":
            "Reprocessing-Steuer der Struktur auf den Wert der verarbeiteten Ausg\u00e4nge. Sie verkleinert schon die Erz-Ersparnis und steckt damit in der Material-Zeile \u2013 hier nur gezeigt, nicht noch einmal abgezogen. Die Reprocessing-Gutschrift (Weg A) ist bereits netto.",
        "Below this sale price per unit you make a loss \u2013 fees, trip and extras included.":
            "Unter diesem Verkaufspreis je St\u00fcck machst du Verlust \u2013 Geb\u00fchren, Fahrt und Zusatzkosten einbezogen.",
        # WARUM ETWAS FEHLT, OBWOHL NICHTS FEHLT (25.09.2026).
        "{n} in running jobs":
            "{n} in laufenden Jobs",
        # DOPPELTE MASKIERUNG (emm680): beim Anlegen des Runs-Schluessels
        # (emm673) stand hier `\\u2713` statt `\u2713`. Der Schluessel war
        # damit der LITERALE Text "covered \u2713 ...", der Code schickt
        # aber das echte Haken-Zeichen - die Uebersetzung griff nie, im
        # deutschen Runplaner stand Englisch. Der alte Schluessel ohne
        # " runs:" ist seit emm673 unbenutzt und faellt weg.
        "(covered \u2713 {plan}/{plan} runs: {gel} delivered \u00b7 {lauf} running)":
            "(gedeckt \u2713 {plan}/{plan} Runs: {gel} geliefert \u00b7 {lauf} laufend)",
        "{n} ({j} in jobs)":
            "{n} ({j} in Jobs)",
        "{n} (all in jobs)":
            "{n} (alle in Jobs)",
        "{n} to build":
            "{n} bauen",
        "{n} to buy":
            "{n} kaufen",
        "done at {z}":
            "fertig um {z}",
        "{n} just delivered, EVE has not updated the hangar yet":
            "{n} eben abgeliefert, EVE hat den Hangar noch nicht aktualisiert",
        "Of these: {h} in the hangar, {j} still in running or finished jobs (they land in the hangar once you deliver them).":
            "Davon: {h} im Hangar, {j} noch in laufenden oder fertigen Jobs (sie liegen im Hangar, sobald du sie ablieferst).",
        "The runs that are still open need {b}. You have {da}, and the open runs still make {p}. That leaves {f} uncovered.":
            "Die noch offenen Runs brauchen {b}. Du hast {da}, und die offenen Runs stellen noch {p} her. Damit bleiben {f} ungedeckt.",
        "{r} of {n} runs open":
            "{r} von {n} Runs offen",
        "{n} running":
            "{n} laufen",
        "ESI does not confirm this":
            "ESI best\u00e4tigt das nicht",
        "waiting for {w} (until {d})":
            "wartet auf {w} (bis {d})",
        "waiting for {w}":
            "wartet auf {w}",
        "consolidate {n} from {who}":
            "{n} von {who} zusammenlegen",
        "You have enough in total ({ges}), but spread over several characters - the biggest holder is {who} with {hat}. A job in EVE can only use the hangar of the character running it, so move {n} over first. Nothing to buy.":
            "Insgesamt hast du genug ({ges}), es liegt nur auf mehreren Charakteren - am meisten hat {who} mit {hat}. Ein Job in EVE kann nur den Hangar des Charakters benutzen, der ihn f\u00e4hrt; schieb also zuerst {n} hin\u00fcber. Nichts zu kaufen.",
        "Master switch for the interval. Off: \u201eNext\u201c offers every flagged order again, the entered days/hours and any per-item intervals are kept but ignored. The switch survives an app restart until you change it yourself.":
            'Hauptschalter für das Intervall. Aus: „Weiter“ bietet wieder jede markierte Order an; die eingetragenen Tage/Stunden und Ausnahmen je Item bleiben gespeichert, zählen aber nicht. Der Schalter überlebt einen App-Neustart, bis du ihn selbst umlegst.',
        "+{n} to run":
            "+{n} nachziehen",
        "(already in the copy buttons)":
            "(in den Kopier-Kn\u00f6pfen enthalten)",
        "{n} more run(s) needed":
            "{n} Run(s) nachziehen",
        "All planned runs of this item are done, but the next stage has used up the output and needs more. Start {n} more run(s). Ingredients you are missing for them are on the shopping list.":
            "Alle geplanten Runs dieses Items sind erledigt, aber die n\u00e4chste Stufe hat das Erzeugnis verbraucht und braucht mehr. Starte {n} Run(s) zus\u00e4tzlich. Fehlende Zutaten daf\u00fcr stehen auf der Einkaufsliste.",
        "The planned runs are used up and the output is gone - start {n} more run(s).":
            "Die geplanten Runs sind aufgebraucht und das Erzeugnis ist verbaut - starte {n} Run(s) zus\u00e4tzlich.",
        "Nobody builds this item, and the remaining runs need more than is in stock.":
            "Dieses Item baut niemand, und die restlichen Runs brauchen mehr, als im Bestand liegt.",
        "{n} still to buy":
            "{n} noch zu kaufen",
        "nothing left to build \u2713":
            "nichts mehr zu bauen \u2713",
        "Every planned run of this item is delivered or running according to ESI (or ticked in the run planner). Nothing to buy, nothing to start.":
            "Jeder geplante Run dieses Items ist laut ESI geliefert oder l\u00e4uft (oder im Runplaner abgehakt). Nichts zu kaufen, nichts zu starten.",
        "Still to build for the open runs: {n} ({r} runs open, delivered and running runs deducted).":
            "F\u00fcr die offenen Runs noch zu bauen: {n} ({r} Runs offen, gelieferte und laufende Runs abgezogen).",
        "{n} units of this are already used up by jobs that are RUNNING right now \u2013 in game the material is gone, but their output is not in the hangar yet, so the plan keeps counting the need. Nothing is really missing here. The number stays as it is on purpose (better to buy too much than too little).":
            "{n} Einheiten davon stecken schon in Jobs, die GERADE LAUFEN \u2013 im Spiel ist das Material weg, ihr Erzeugnis liegt aber noch nicht im Hangar, also z\u00e4hlt der Plan den Bedarf weiter mit. Hier fehlt in Wahrheit nichts. Die Zahl bleibt absichtlich stehen (lieber zu viel kaufen als zu wenig).",
        # emm620: ESI-Verzug auf der Stock-locations-Seite (/assets/ bis zu
        # 1 h gecacht - Jobs, die danach starteten, haben ihr Material im
        # Spiel schon verbraucht, ESI zeigt den Hangar aber noch voll).
        "{n} item(s) corrected for jobs that already consumed material ESI hasn't shown yet":
            "{n} Posten um Material korrigiert, das laufende Jobs schon verbraucht haben, ESI aber noch nicht zeigt",
        # emm622: Bauplan-Zuordnung je fehlendem Posten direkt sichtbar
        # (vorher nur im Hover-Tooltip).
        "One copy job for: {names}":
            "Ein Kopierjob f\u00fcr: {names}",
        "incl. {p} % safety buffer":
            "inkl. {p} % Puffer",
        "needed by: {plan}":
            "benötigt von: {plan}",
        "\u201eBuild cost/unit\u201c above accounts for batch rounding/surplus for your quantity \u2013 small quantities cost more per unit, large ones less. The tree shows the recipe structure. Blue = build, grey = buy; right-click \u2192 in-game market.":
            "\u201eBaukosten/Stk\u201c oben ber\u00fccksichtigt Batch-Rundung/Verschnitt f\u00fcr deine Menge \u2013 kleine Mengen sind teurer/St\u00fcck, gro\u00dfe g\u00fcnstiger. Der Baum zeigt die Rezept-Struktur. Blau = bauen, grau = kaufen; Rechtsklick \u2192 Ingame-Markt.",
        "Accounts for batch rounding and surplus for your quantity \u2013 small quantities cost more per unit, large ones less.":
            "Ber\u00fccksichtigt Batch-Rundung und Verschnitt f\u00fcr deine Menge \u2013 kleine Mengen sind teurer je St\u00fcck, gro\u00dfe g\u00fcnstiger.",
        "Blue = will be built, grey = will be bought. Right-click \u2192 in-game market.":
            "Blau = wird gebaut, grau = wird gekauft. Rechtsklick \u2192 Ingame-Markt.",
        "Settings were not readable \u2013 defaults apply. The old file is at: {path}":
            "Einstellungen waren nicht lesbar \u2013 es gelten die Vorgaben. Die alte Datei liegt unter: {path}",
        "Your settings.json could not be read. The program continues with default values.\n\nThe old file was NOT deleted, it is here:\n{path}\n\nYour characters, transactions and build plans are NOT affected \u2013 they live in the database, not in this file. Only settings such as fees, standings and hub selection are affected.":
            "Deine settings.json konnte nicht gelesen werden. Das Programm arbeitet mit den Vorgabewerten weiter.\n\nDie alte Datei wurde NICHT gel\u00f6scht, sie liegt hier:\n{path}\n\nDeine Charaktere, Transaktionen und Baupl\u00e4ne sind davon NICHT betroffen \u2013 die stehen in der Datenbank, nicht in dieser Datei. Betroffen sind nur Einstellungen wie Geb\u00fchren, Standings und Hub-Auswahl.",
        "EVE Motor Market knows only {have} of {total} items with a price history in {hub}.\n\nWithout it, Daytrade, Swing Trade and Regional Trading stay almost empty. (The Build tab keeps working, but then rates the demand as unknown.)\n\nLoad the histories for this hub in the background now? You can keep working normally and cancel at any time \u2013 what has already been fetched stays saved.":
            "EVE Motor Market kennt in {hub} erst {have} von {total} Items mit Preisverlauf.\n\nOhne ihn bleiben Daytrade, Swing Trade und Regional Trading fast leer. (Der Bauen-Tab arbeitet weiter, bewertet den Absatz dann aber als unbekannt.)\n\nVerl\u00e4ufe f\u00fcr diesen Hub jetzt im Hintergrund laden? Du kannst normal weiterarbeiten, und abbrechen kannst du jederzeit \u2013 schon Geholtes bleibt gespeichert.",
        "this hub":
            "diesem Hub",
        "Loading price histories \u2026 ({n} open)":
            "Lade Preisverl\u00e4ufe \u2026 ({n} offen)",
        "No character linked \u2013 link a character here first. Until then the tool calculates with base values without skills (7.5 % tax, 3 % broker), i.e. more cautiously than your real fees.":
            "Kein Charakter verkn\u00fcpft \u2013 zuerst hier einen Charakter verkn\u00fcpfen. Bis dahin rechnet das Tool mit Grundwerten ohne Skills (7,5 % Steuer, 3 % Broker), also vorsichtiger als deine echten Geb\u00fchren.",
        "The tool is free and stays free.\n\nIf it helps you, I would be happy about a donation IN GAME:\n\u2022 Corporation: {corp}\n\u2022 Open the corporation window in game and use \u201eGive Money\u201c / a contract there.\n\nThank you \u2013 but everything works the same without a donation.":
            "Das Tool ist kostenlos und bleibt es.\n\nWenn es dir hilft, freue ich mich \u00fcber eine Spende INGAME:\n\u2022 Corporation: {corp}\n\u2022 Im Spiel das Corporation-Fenster \u00f6ffnen und dort \u201eGive Money\u201c / Kontrakt nutzen.\n\nDanke \u2013 aber ohne Spende funktioniert alles genauso.",
        "\u2705 Sent to \u201e{name}\u201c \u2013 the info window of \u201e{corp}\u201c opens in game (this character must be logged in on the client).":
            "\u2705 An \u201e{name}\u201c gesendet \u2013 das Info-Fenster von \u201e{corp}\u201c \u00f6ffnet sich im Spiel (dieser Charakter muss im Client eingeloggt sein).",
        "Hub switched to {hub} \u2013 please run \u201eMarket scan\u201c.":
            "Hub auf {hub} gewechselt \u2013 bitte \u201eMarkt-Scan\u201c.",
        "Hub switched to {hub}. The portfolio still compares against \u201e{scan}\u201c \u2013 until the next \u201eMarket scan\u201c.":
            "Hub auf {hub} gewechselt. Das Portfolio vergleicht noch gegen \u201e{scan}\u201c \u2013 bis zum n\u00e4chsten \u201eMarkt-Scan\u201c.",
        "Asking GitHub \u2026":
            "Frage GitHub \u2026",
        "\u2b06 New version available: {new} (you have {own}).":
            "\u2b06 Neue Fassung verf\u00fcgbar: {new} (du hast {own}).",
        "New program version":
            "Neue Programm-Version",
        "Could not compare ({why}). Your version: {own}. Check: https://github.com/{repo}/releases":
            "Konnte nicht vergleichen ({why}). Deine Fassung: {own}. Nachsehen: https://github.com/{repo}/releases",
        "\u2705 You have the latest version ({own}).":
            "\u2705 Du hast die neueste Fassung ({own}).",
        "Could not reach GitHub. Your version: {own}. Check: https://github.com/{repo}/releases":
            "Konnte GitHub nicht erreichen. Deine Fassung: {own}. Nachsehen: https://github.com/{repo}/releases",
        "Current state remembered \u2705\n\nEVE server version: {srv}\nRecipe data (SDE): {sde}\n\nOn the next click I compare with this state and tell you whether EVE had an update in the meantime.":
            "Aktueller Stand gemerkt \u2705\n\nEVE-Server-Version: {srv}\nBaurezepte-Daten (SDE): {sde}\n\nBeim n\u00e4chsten Klick vergleiche ich mit diesem Stand und sage dir, ob EVE zwischenzeitlich ein Update hatte.",
        "unknown":
            "unbekannt",
        "No NEW update since the last notice \u2013 BUT: the patch reported back then has not been loaded yet. Your recipes are still outdated.\n\nOpen \u201eLoad SDE\u201c now?":
            "Kein NEUES Update seit dem letzten Hinweis \u2013 ABER: der damals gemeldete Patch wurde noch nicht geladen. Deine Baurezepte sind weiterhin veraltet.\n\nJetzt \u201eSDE laden\u201c \u00f6ffnen?",
        "\u26A0 EVE had an update":
            "\u26A0 EVE hatte ein Update",
        "\u2192 Recommendation: reload the recipes so build times and materials are current.\n\nNote: if build times or structure bonuses (e.g. Tatara reaction time) look odd after reloading, a game rule may have changed. The tool cannot update itself \u2013 please report such cases so they can be adjusted in the program.\n\nOpen \u201eLoad SDE\u201c now?":
            "\u2192 Empfehlung: Baurezepte neu laden, damit Bauzeiten und Materialien aktuell sind.\n\nHinweis: Falls nach dem Neu-Laden Bauzeiten oder Struktur-Boni (z.B. Tatara-Reaktionszeit) komisch aussehen, kann sich eine Spielregel ge\u00e4ndert haben. Das Tool kann sich nicht selbst updaten \u2013 solche F\u00e4lle bitte melden, damit sie im Programm angepasst werden.\n\nJetzt \u201eSDE laden\u201c \u00f6ffnen?",
        "Recipes":
            "Baurezepte",
        "Recipes + build times are already loaded.\n\nA fresh download (~140 MB) is only needed if EVE had an update. Download again anyway?":
            "Baurezepte + Bauzeiten sind bereits geladen.\n\nEin Neu-Download (~140 MB) ist nur n\u00f6tig, wenn EVE ein Update hatte. Trotzdem neu herunterladen?",
        "Loading SDE database \u2026 {d}/{tot} MB (please wait)":
            "Lade SDE-Datenbank \u2026 {d}/{tot} MB (bitte warten)",
        "Warning: only {m} materials / {p} products loaded \u2013 the source returned unexpected data. Please try again or report the numbers to me.":
            "Achtung: nur {m} Materialien / {p} Produkte geladen \u2013 die Quelle lieferte unerwartete Daten. Bitte erneut versuchen oder mir die Zahlen melden.",
        "Recipes loaded. \u201eBelow build price\u201c usable.":
            "Baurezepte geladen. \u201eUnter Baupreis\u201c nutzbar.",
        "Recipes loaded.":
            "Baurezepte geladen.",
        "Please run \u201eMarket scan\u201c first.":
            "Bitte zuerst \u201eMarkt-Scan\u201c.",
        "The compact/meta-level filter needs a current SDE \u2013 please run \u201eLoad SDE\u201c once (again), then metaLevel is available.":
            "Der Compact/Meta-Level-Filter braucht eine aktuelle SDE \u2013 bitte einmal \u201eSDE laden\u201c (neu), dann steht metaLevel bereit.",
        "No items of this category/meta class in the current hub scan.":
            "Keine Items in dieser Kategorie/Meta-Klasse im aktuellen Hub-Scan.",
        "Gold search":
            "Gold-Suche",
        "Gold search filtered to markets that can absorb ~{cap} ({n} hits).":
            "Gold-Suche gefiltert auf M\u00e4rkte, die ~{cap} aufnehmen k\u00f6nnen ({n} Treffer).",
        "{name} \u2013 no history in the cache.":
            "{name} \u2013 kein Verlauf im Cache.",
        "{n} gold items added to the shopping list (quantity 1 \u2013 please adjust).":
            "{n} Gold-Items in die Einkaufsliste (Menge 1 \u2013 bitte anpassen).",
        "{n} items added to the shopping list, 1 unit each \u2013 please adjust the quantity there.":
            "{n} Items in die Einkaufsliste \u00fcbernommen, je 1 St\u00fcck \u2013 bitte die Menge dort anpassen.",
        " \u00b7 the buy orders there take {n} with profit":
            " \u00b7 die Kauf-Orders dort nehmen {n} mit Gewinn",
        " \u00b7 about {n} sell there in {d} days":
            " \u00b7 dort werden etwa {n} in {d} Tagen verkauft",
        " \u00b7 nothing was sold there in the last 30 days":
            " \u00b7 dort wurde in den letzten 30 Tagen nichts verkauft",
        "Please switch \u201eOpen in game\u201c on in the settings and re-link the character (permission esi-ui.open_window.v1).":
            "Bitte in Einstellungen \u201eIngame \u00f6ffnen\u201c auf An stellen und den Charakter neu verkn\u00fcpfen (Berechtigung esi-ui.open_window.v1).",
        "\u2705 Sent to \u201e{name}\u201c \u2013 the market window opens in game (this character must be logged in on the client).":
            "\u2705 An \u201e{name}\u201c gesendet \u2013 Marktfenster \u00f6ffnet sich im Spiel (dieser Charakter muss im Client eingeloggt sein).",
        "Opening the market failed: ":
            "Markt \u00f6ffnen fehlgeschlagen: ",
        "Your login predates the scope change.\n\n\u2192 FIX: open the Characters tab, \u201e\u2715 Remove\u201c the character and link it again. The token then has all permissions (incl. open market + read skills) and it works again.\n\n(Technical: ":
            "Dein Login ist nach der Scope-\u00c4nderung veraltet.\n\n\u2192 L\u00d6SUNG: Charaktere-Tab \u00f6ffnen, den Charakter \u201e\u2715 Entfernen\u201c und neu verkn\u00fcpfen. Danach hat der Token alle Berechtigungen (inkl. Markt \u00f6ffnen + Skills lesen) und es funktioniert wieder.\n\n(Technisch: ",
        "\n\nCommon causes:\n\u2022 The market window is not open in game \u2013 EVE can only load the item into an already open market window.\n\u2022 The character is not logged in right now.\n\u2022 Not re-linked after the scope change \u2192 Characters tab: remove and link again.":
            "\n\nH\u00e4ufige Ursachen:\n\u2022 Das Marktfenster ist im Spiel nicht ge\u00f6ffnet \u2013 EVE kann das Item nur in ein bereits offenes Marktfenster laden.\n\u2022 Der Charakter ist gerade nicht im Spiel eingeloggt.\n\u2022 Nach Scope-\u00c4nderung nicht neu verkn\u00fcpft \u2192 Charaktere-Tab: entfernen und neu verkn\u00fcpfen.",
        "{copies} copies \u00d7 {runs} runs - derived automatically from the invention success chance (Invention tab).":
            "{copies} Kopien \u00d7 {runs} Runs - automatisch aus der Invention-Erfolgschance abgeleitet (Invention-Tab).",
        "{n} item(s) loaded from ESI - exact values per item (incl. BPO/BPC) in the Blueprints tab.":
            "{n} Item(s) aus ESI geladen - genaue Werte je Item (inkl. BPO/BPC) im Blueprints-Tab.",
        "No ESI access or no linked characters.":
            "Kein ESI-Zugang oder keine verkn\u00fcpften Charaktere.",
        "No items at this stage.":
            "Keine Items in dieser Stufe.",
        "{a} of {b} items covered":
            "{a} von {b} Items abgedeckt",
        " ({n} as BPO)":
            " ({n} als BPO)",
        " - exact values per item in the Blueprints tab, the run planner uses them directly for scheduling.":
            " - genaue Werte je Item im Blueprints-Tab, der Runplaner nutzt sie direkt f\u00fcr die Zeitplanung.",
        "{a}/{b} items covered by ESI blueprints \u2713":
            "{a}/{b} Items mit ESI-Blaupausen abgedeckt \u2713",
        "Build cost per stage appears here once you have calculated a stage.":
            "Baukosten je Stufe erscheinen hier, sobald du eine Stufe gerechnet hast.",
        "Only this stage is calculated \u2013 click the others to compare.<br>":
            "Nur diese Stufe ist gerechnet \u2013 klick die anderen an, um zu vergleichen.<br>",
        "The SDE does not know any implant bonuses yet.\n\nPlease click \u201eLoad SDE\u201c at the top once and confirm the fresh download with \u201eYes\u201c when asked (once, approx. 140\u2009MB). Then reopen this dialog.":
            "Die SDE kennt noch keine Implantat-Boni.\n\nBitte einmal oben \u201eSDE laden\u201c klicken und beim Nachfragen mit \u201eJa\u201c den Neu-Download best\u00e4tigen (einmalig, ca. 140\u2009MB). Danach diesen Dialog neu \u00f6ffnen.",
        "Fetching system index from ESI \u2026":
            "System-Index wird aus ESI geholt \u2026",
        "Fetching system index + security from ESI \u2026":
            "System-Index + Sicherheit werden aus ESI geholt \u2026",
        "NPC station (no rigs)":
            "NPC-Station (keine Rigs)",
        "\u2192 Blueprint material efficiency: {me} %   \u00b7   Rig bonuses (ME/TE) now come from the assigned structure (in the \u201eStructure fitting\u201c, category-specific per build plan).":
            "\u2192 Blueprint-Material-Effizienz: {me} %   \u00b7   Rig-Boni (ME/TE) kommen jetzt aus der zugewiesenen Struktur (im \u201eStruktur-Fitting\u201c, kategorie-spezifisch je Bauplan).",
        "Build plan":
            "Bauplan",
        "Run \u201eMarket scan\u201c first - the market prices are missing.":
            "Erst \u201eMarkt-Scan\u201c - es fehlen die Marktpreise.",
        "Calculating build plan for {name} \u2026":
            "Berechne Bauplan f\u00fcr {name} \u2026",
        "{name} cannot be planned right now: EVE's reference prices could not be loaded, and at least one material has no sell price at {hub}. Try again in a minute.":
            "{name} lässt sich gerade nicht planen: Die Richtpreise von EVE konnten nicht geladen werden, und mindestens ein Material hat an {hub} keinen Sell-Preis. Versuche es in einer Minute noch einmal.",
        "{name} cannot be planned yet: there are no market prices for {hub}. Run the market scan for this hub first.":
            "{name} lässt sich noch nicht planen: für {hub} gibt es keine Marktpreise. Starte zuerst den Market scan für diesen Hub.",
        "{name} cannot be built: MoMa has no recipe for it. If the item is new in the game, press \u201eLoad SDE\u201c.":
            '{name} lässt sich nicht bauen: MoMa hat kein Rezept dafür. Ist das Item neu im Spiel, drücke „SDE laden“.',
        "{name} cannot be planned at {hub}: {n} material(s) have neither a sell price there nor a reference price from EVE.":
            "{name} lässt sich an {hub} nicht planen: {n} Material(ien) haben dort weder einen Sell-Preis noch einen Richtpreis von EVE.",
        "Choose a hub where they are sold (for example Jita) and run the market scan again.":
            "Wähle einen Hub, an dem sie verkauft werden (zum Beispiel Jita), und starte den Market scan neu.",
        "{name} cannot be built, or a material cannot be priced (market scan current?).":
            "{name} ist nicht baubar, oder ein Material l\u00e4sst sich nicht bepreisen (Markt-Scan aktuell?).",
        "Build plan error: ":
            "Bauplan-Fehler: ",
        "Does not fit in one trip":
            "Passt nicht in eine Fahrt",
        "The shopping list has {vol} m\u00b3, your cargo hold {cap} m\u00b3.\nThat is {n} trips.\n\nAdd anyway?":
            "Die Einkaufsliste hat {vol} m\u00b3, dein Frachtraum {cap} m\u00b3.\nDas sind {n} Fahrten.\n\nTrotzdem hinzuf\u00fcgen?",
        "Mark \u201e{name}\u201c as completed?\n\nThe plan then counts as finished, even if the ESI check never reaches the full quantity.":
            "\u201e{name}\u201c als abgeschlossen markieren?\n\nDer Plan gilt danach als fertig, auch wenn der ESI-Check die volle St\u00fcckzahl nie erreicht.",
        "\n\nThe material reservation is RELEASED in the process \u2013 other build plans then see the material as available again.":
            "\n\nDie Material-Reservierung wird dabei FREIGEGEBEN \u2013 andere Baupl\u00e4ne sehen das Material dann wieder als verf\u00fcgbar.",
        "Complete plan?":
            "Plan abschlie\u00dfen?",
        "End products":
            "Endprodukte",
        "Components":
            "Komponenten",
        "Reactions":
            "Reaktionen",
        "profitable only":
            "nur profitable",
        "Inventable T2":
            "Erfindbare T2",
        "\u26a0 Sample data ({n}) \u2013 no characters linked or blueprint scope missing. Re-link the character in game.":
            "\u26a0 Beispieldaten ({n}) \u2013 keine Charaktere verkn\u00fcpft oder Blueprint-Scope fehlt. Im Spiel Charakter neu verkn\u00fcpfen.",
        "{n} blueprints loaded. For profit/ISK per hour: load recipes (Scanner: \u201eLoad SDE\u201c) + one market scan.":
            "{n} Blueprints geladen. F\u00fcr Gewinn/ISK-Std: SDE laden (Scanner: \u201eSDE laden\u201c) + einmal Markt-Scan.",
        "{n} blueprints":
            "{n} Blueprints",
        "runs each":
            "Runs je Job",
        " \xb7 {n} inventable T2 from your T1":
            " \u00b7 {n} erfindbare T2 aus deinen T1",
        " \u00b7 {prof} of {calc} profitable":
            " \u00b7 {prof} von {calc} profitabel",
        "Tip: sort by \u201eISK/h\u201c for the best hourly rate.":
            "Tipp: nach \u201eISK/Std\u201c sortieren f\u00fcr den besten Stundenlohn.",
        "  \u26a0 {n} structure(s) without a name: ":
            "  \u26a0 {n} Struktur(en) ohne Namen: ",
        " \u2013 ESI error limit reached, run \u201eLoad blueprints\u201c again in about 1 min for the rest.":
            " \u2013 ESI-Error-Limit erreicht, in ca. 1 Min. erneut \u201eBlueprints laden\u201c f\u00fcr die restlichen.",
        "  \u26a0 Category has >500 missing items \u2013 only the first ones shown. For the complete list, choose a group as well.":
            "  \u26a0 Kategorie hat >500 fehlende Items \u2013 nur die ersten gezeigt. F\u00fcr die komplette Liste zus\u00e4tzlich eine Gruppe w\u00e4hlen.",
        "(not buildable / no market product)":
            "(nicht baubar / kein Marktprodukt)",
        "Find locations and link all":
            "Orte finden und alle verkn\u00fcpfen",
        "  ({n} open)":
            "  ({n} offen)",
        "  \u2713 all linked":
            "  \u2713 alle verkn\u00fcpft",        "\u2014 none (assets not location-bound) \u2014":
            "\u2014 keine (Assets nicht ortsgebunden) \u2014",
        "\u2192 Effective (security \u00d7{sec}):  Material up to \u2212{me} %  \u00b7  Time \u2212{te} %  \u00b7  Reaction mat up to \u2212{rme} %  \u00b7  Job cost \u2212{cost} %\n(Material rigs only affect the matching item type \u2013 e.g. \u201eAdvanced Component\u201c not the ship hull.)":
            "\u2192 Effektiv (Sicherheit \u00d7{sec}):  Material bis \u2212{me} %  \u00b7  Zeit \u2212{te} %  \u00b7  Reakt-Mat bis \u2212{rme} %  \u00b7  Job-Kosten \u2212{cost} %\n(Material-Rigs wirken nur auf die passende Item-Art \u2013 z. B. \u201eAdvanced Component\u201c nicht auf die Schiffsh\u00fclle.)",
        "Split yourself: {items} items \u00b7 {runs} runs in total \u2013 spread the blueprints across your characters yourself.":
            "Selber aufteilen: {items} Items \u00b7 {runs} Runs gesamt \u2013 verteile die Blaupausen selbst auf deine Chars.",
        "Order: reactions (Intermediate first, then Composite) \u2192 components \u2192 end product. \u201e\u00d7BP\u201c = that many copies you have per setup (that many jobs in parallel).":
            "Reihenfolge: Reaktionen (erst Intermediate, dann Composite) \u2192 Komponenten \u2192 Endprodukt. \u201e\u00d7BP\u201c = so viele Kopien hast du laut Setup (so viele Jobs parallel).",
        "\u201eFind blueprints\u201c works with the scanner filters (preset, category, tech level, margin \u2026) and therefore needs the scanner page. Please click \u201eScanner\u201c in the bar on the right and try again there.":
            "\u201eBlaupausen suchen\u201c arbeitet mit den Scanner-Filtern (Preset, Kategorie, Tech-Stufe, Marge \u2026) und braucht deshalb die Scanner-Seite. Bitte in der Leiste rechts auf \u201eScanner\u201c klicken und es dort erneut versuchen.",
        'Please press „Market scan“ at the top first.':
            'Bitte zuerst oben „Markt-Scan“ drücken.',
        "No buildable items (T1\u2013T3) of this category/tech level in the current scan.":
            "Keine baubaren Items (T1\u2013T3) in dieser Kategorie/Tech-Stufe im aktuellen Scan.",
        "{n} capital ships found \u00b7 {priced} with build-cost estimate \u00b7 {contract} with contract sale price (margin/profit calculated for those only). \u00d8 daily volume/volatility do not exist for contracts - no price history in ESI for them.":
            "{n} Capital-Schiffe gefunden \u00b7 {priced} mit Baukosten-Sch\u00e4tzung \u00b7 {contract} mit Contract-Verkaufspreis (Marge/Gewinn nur f\u00fcr die berechnet). \u00d8 Tagesvolumen/Volatilit\u00e4t gibt's f\u00fcr Contracts nicht - keine Preis-Historie in ESI daf\u00fcr.",
        "Contract scan finished (all of New Eden): {n} capital type(s) with public offers found. Public contracts only - ESI does not see alliance-internal ones without Director/Accountant access to the respective corp.":
            "Contract-Scan fertig (ganz New Eden): {n} Capital-Typ(en) mit \u00f6ffentlichem Angebot gefunden. Nur \u00f6ffentliche Contracts - Allianz-interne sieht ESI nicht ohne Director/Accountant-Zugang zur jeweiligen Corp.",        "{n} hold candidates. ":
            "{n} Halten-Kandidaten. ",
        "Sortable by column click \u00b7 double-click = history \u00b7 right-click = open in game / shopping list.":
            "Sortierbar per Spaltenklick \u00b7 Doppelklick = Verlauf \u00b7 Rechtsklick = Ingame \u00f6ffnen / Einkaufsliste.",
        "\u2728 Swing gold search \u2013 best items to collect":
            "\u2728 Swing Gold-Suche \u2013 beste Items zum Einsammeln",
        "Swing gold filtered to markets that can absorb ~{cap} ({n} hits).":
            "Swing-Gold gefiltert auf M\u00e4rkte, die ~{cap} aufnehmen k\u00f6nnen ({n} Treffer).",
        "{name} added to the shopping list.":
            "{name} in die Einkaufsliste.",
        "0  \u2013 not on site":
            "0  \u2013 nicht vor Ort",
        "Nothing copied \u2013 the plan has 0 {what} (everything is built or covered from stock/jobs, see status per row).":
            "Nichts kopiert \u2013 der Plan hat 0 {what} (alles wird gebaut oder ist aus Bestand/Jobs gedeckt, s. Status je Zeile).",
        "No {what} to copy.":
            "Keine {what} zum Kopieren.",
        "Floor calculation":
            "Boden-Rechnung",
        "Please run \u201eLoad SDE\u201c first.":
            "Bitte zuerst \u201eSDE laden\u201c.",
        "No build recipe found for this item.":
            "Kein Bau-Rezept f\u00fcr dieses Item gefunden.",
        "{n} swing items added to the shopping list.":
            "{n} Swing-Items in die Einkaufsliste \u00fcbernommen.",
        "Enable structures":
            "Strukturen aktivieren",
        "Please switch \u201eStructure markets\u201c on in the settings first and re-link the character (for the structure permission).":
            "Bitte erst in Einstellungen \u201eStruktur-M\u00e4rkte\u201c auf An stellen und den Charakter neu verkn\u00fcpfen (f\u00fcr die Struktur-Berechtigung).",
        "Character missing":
            "Charakter fehlt",
        "Link a character with market access first.":
            "Erst einen Charakter verkn\u00fcpfen, der Marktzugang hat.",
        "Auto search failed \u2013 please enter the ID manually.":
            "Auto-Suche fehlgeschlagen \u2013 bitte ID manuell.",
        "Link a character with access to the structure first.":
            "Erst einen Charakter verkn\u00fcpfen, der Zugang zur Struktur hat.",
        "Not assigned":
            "Nicht zugeordnet",
        "These build structures could NOT be assigned:\n\n":
            "Diese Bau-Strukturen konnten NICHT zugeordnet werden:\n\n",
        "\n\nReal locations found:\n":
            "\n\nGefundene echte Orte:\n",
        "\n\nAssignment is by NAME (system + name). If your build structure above is named differently from the real structure, name it the same (Edit \u2192 Name) \u2013 then it works by itself on the next click.\nIf a location is not in the list at all, ESI found neither assets nor orders there.\n\nImmediate alternative: set the stock scope in the build plan to \u201e Everywhere\u201c \u2013 then material at ANY location counts, linked or not.":
            "\n\nZugeordnet wird \u00fcber den NAMEN (System + Name). Hei\u00dft deine Bau-Struktur oben anders als die echte Struktur, benenne sie gleich (Bearbeiten \u2192 Name) \u2013 dann klappt es beim n\u00e4chsten Klick von selbst.\nSteht ein Ort gar nicht in der Liste, hat ESI dort weder Assets noch Orders gefunden.\n\nSofort-Alternative: im Bauplan den Bestands-Scope auf \u201e \u00dcberall\u201c stellen \u2013 dann z\u00e4hlt Material an JEDEM Ort, egal ob verkn\u00fcpft.",
        "Structures linked":
            "Strukturen verkn\u00fcpft",
        "These build structures are now linked to their real location \u2013 their assets count in the build plan from now on:\n\n":
            "Diese Bau-Strukturen sind jetzt mit ihrem echten Ort verkn\u00fcpft \u2013 ihre Assets z\u00e4hlen ab sofort im Bauplan:\n\n",
        "\n\nLeft without a link: ":
            "\n\nOhne Verkn\u00fcpfung blieben: ",
        "\nESI found neither assets nor orders there \u2013 so you currently have nothing there. That is not an error: as soon as material lies there, it is detected automatically on the next click.":
            "\nDort hat ESI weder Assets noch Orders gefunden \u2013 du hast dort also aktuell nichts. Das ist kein Fehler: sobald dort Material liegt, wird es beim n\u00e4chsten Klick automatisch erkannt.",
        "Structures added":
            "Strukturen hinzugef\u00fcgt",
        "Found and saved:\n\n":
            "Gefunden und gespeichert:\n\n",
        '\n\nYou can now pick it with „Edit“ on a structure card, field „Real EVE structure“.':
            '\n\nDu kannst sie jetzt über „Bearbeiten“ auf einer Struktur-Karte auswählen, Feld „Echte EVE-Struktur“.',
        "No new structures":
            "Keine neuen Strukturen",
        "No new structures found in your assets/orders \u2013 either they are already saved (then they are already in the dropdown), or the character has nothing there.":
            "Keine neuen Strukturen in deinen Assets/Orders gefunden \u2013 entweder sind sie schon gespeichert (dann stehen sie schon im Dropdown), oder der Charakter hat dort nichts.",
        "Structure search failed":
            "Struktur-Suche fehlgeschlagen",
        "Could not load assets/orders: ":
            "Konnte Assets/Orders nicht laden: ",
        "Searching your structures (assets + orders) \u2026 takes 10\u201320 s":
            "Suche deine Strukturen (Assets + Orders) \u2026 dauert 10\u201320 s",
        "Not recognised":
            "Nicht erkannt",
        "Could not find a structure ID. In game, dock at the structure or station, right-click its name and choose \u201eCopy Info\u201c, then paste that here - or enter the plain ID (digits only).":
            "Konnte keine Struktur-ID finden. Docke ingame an der Struktur oder Station an, Rechtsklick auf ihren Namen, \u201eCopy Info\u201c w\u00e4hlen und das hier einf\u00fcgen - oder gib die reine ID (nur Ziffern) ein.",
        "  \u2013 no results (old table discarded).":
            "  \u2013 keine Ergebnisse (alte Tabelle verworfen).",
        "{n} items added to the shopping list.":
            "{n} Items in die Einkaufsliste.",
        "buy orders":
            "Buy-Orders",
        "sell orders":
            "Sell-Orders",
        "Loading {side} for {name} \u2026":
            "Lade {side} f\u00fcr {name} \u2026",
        "Could not load orders: ":
            "Konnte Orders nicht laden: ",
        "choose a quantity or click an order.":
            "Menge w\u00e4hlen oder eine Order anklicken.",
        "{name} is already in the shopping list \u2013 change the quantity there or remove it first. (No double purchase.)":
            "{name} liegt schon in der Einkaufsliste \u2013 Menge dort \u00e4ndern oder erst entfernen. (Kein Doppelkauf.)",
        "{name} is already in the shopping list.":
            "{name} ist bereits in der Einkaufsliste.",
        "{qty} {name} added to the shopping list.":
            "{qty} {name} zur Einkaufsliste hinzugef\u00fcgt.",
        "No sale price available.":
            "Kein Verkaufspreis verf\u00fcgbar.",
        "Sale price {price} for {name} copied \u2013 paste it into the price field of the sell order in game (undercuts the best sell by one tick).":
            "Verkaufspreis {price} f\u00fcr {name} kopiert \u2013 im Spiel ins Preisfeld der Verkaufs-Order einf\u00fcgen (unterbietet den besten Sell um einen Tick).",
        # ZIEL-PREIS-MODUS: dieselbe Zahl, aber eine ANDERE Bedeutung -
        # deshalb ein eigener Satz und nicht derselbe mit Zusatz.
        "Sale price {price} for {name} copied \u2013 that is YOUR target margin on the average buy price, independent of the current market price.":
            "Verkaufspreis {price} f\u00fcr {name} kopiert \u2013 das ist DEINE Ziel-Marge auf den \u00d8-Einkaufspreis, unabh\u00e4ngig vom aktuellen Marktpreis.",
        "Sale price {price} for {name} copied \u2013 your target price would be BELOW the current market here, so this is the market price minus one tick: it sells just as fast and earns more than your target margin.":
            "Verkaufspreis {price} f\u00fcr {name} kopiert \u2013 dein Ziel-Preis l\u00e4ge hier UNTER dem aktuellen Markt, deshalb ist das der Marktpreis minus einen Tick: verkauft genauso schnell und bringt mehr als deine Ziel-Marge.",
        "\u201e{name}\u201c copied \u2013 paste into the search in the inventory.":
            "\u201e{name}\u201c kopiert \u2013 im Inventar in die Suche einf\u00fcgen.",
        "Orders checked: {b} buy ({nb} to adjust), {s} sell ({ns} to adjust":
            "Orders gepr\u00fcft: {b} Buy ({nb} nachbessern), {s} Sell ({ns} nachbessern",
        ", {n} of them only at a loss":
            ", davon {n} nur mit Verlust",
        "{name}: this new price probably leads to a loss or zero profit.":
            "{name}: dieser neue Preis f\u00fchrt vermutlich zu Verlust oder Nullsummen-Gewinn.",
        "\n\nCopy anyway?":
            "\n\nTrotzdem kopieren?",
        "Copy anyway":
            "Trotzdem kopieren",
        "New price {price} for {name} copied \u2013 in game right-click the order, \u201emodify\u201c and paste.":
            "Neuer Preis {price} f\u00fcr {name} kopiert \u2013 ingame die Order per Rechtsklick \u201e\u00e4ndern\u201c und einf\u00fcgen.",
        "Work-through mode on: \u201eNext\u201c opens each order to adjust one after another + copies the price (you do the modifying in game).":
            "Abarbeiten-Modus an: \u201eN\u00e4chste\u201c \u00f6ffnet der Reihe nach jede nachzubessernde Order + kopiert den Preis (\u00e4ndern machst du ingame).",
        "Work-through mode off.":
            "Abarbeiten-Modus aus.",
        "No orders to adjust on this page \u2013 run \u201eCheck orders\u201c first.":
            "Keine nachzubessernden Orders auf dieser Seite \u2013 erst \u201eOrders pr\u00fcfen\u201c.",
        "End of list \u2013 starting over":
            "Liste durch \u2013 von vorn",
        "[{i}/{n}] {name}: market opened, new price {price} copied \u2013 in game \u201emodify\u201c the order + paste, then \u201eNext\u201c.":
            "[{i}/{n}] {name}: Markt ge\u00f6ffnet, neuer Preis {price} kopiert \u2013 ingame Order \u201e\u00e4ndern\u201c + einf\u00fcgen, dann \u201eN\u00e4chste\u201c.",
        "Sell list cleared \u2013 \u201eFill from portfolio\u201c brings it back.":
            "Verkaufsliste geleert \u2013 \u201eAus Portfolio f\u00fcllen\u201c holt sie zur\u00fcck.",
        "{n} items \u2013 the sell window only takes {lim} at once, so work in {blocks} blocks.":
            "{n} Items \u2013 das Verkaufsfenster nimmt nur {lim} auf einmal, also in {blocks} Bl\u00f6cken arbeiten.",
        "No character linked \u2013 orders cannot be checked.":
            "Kein Charakter verkn\u00fcpft \u2013 Orders nicht pr\u00fcfbar.",
        "Checking open buy orders \u2026":
            "Pr\u00fcfe offene Buy-Orders \u2026",
        "Checking open sell orders \u2026":
            "Pr\u00fcfe offene Sell-Orders \u2026",
        "Sell list is empty.":
            "Verkaufsliste ist leer.",
        "Loading current sell prices ({hub}) \u2026":
            "Lade aktuelle Sell-Preise ({hub}) \u2026",
        "Fetching sell prices ({hub}) for {n} row(s) \u2026":
            "Hole Sell-Preise ({hub}) f\u00fcr {n} Zeile(n) \u2026",
        "{n} rows copied \u2013 CAREFUL: the sell window only takes {lim} items at once. Work in {blocks} blocks: select and paste {lim} items first, then the next ones.":
            "{n} Zeilen kopiert \u2013 ACHTUNG: das Verkaufsfenster nimmt nur {lim} Items auf einmal. Arbeite in {blocks} Bl\u00f6cken: erst {lim} Items markieren und einf\u00fcgen, dann die n\u00e4chsten.",
        "{n} rows copied \u2013 in the sell window choose \u201eImport prices from clipboard (Decimal Point)\u201c. Tip: drag exactly {n} items into the sell window before pasting - if the count differs, the total proceeds are off too.":
            "{n} Zeilen kopiert \u2013 im Verkaufsfenster \u201eImport prices from clipboard (Decimal Point)\u201c w\u00e4hlen. Tipp: zieh genau {n} Items ins Verkaufsfenster, bevor du einf\u00fcgst - weicht die Anzahl ab, stimmt am Ende auch der Gesamterl\u00f6s nicht.",
        "Limited by the sell orders: more would cost too much.":
            "Durch die Sell-Orders begrenzt: mehr w\u00fcrde zu teuer.",
        "Suggestion: {units} units  \u2248 {isk}  (= {pct} % of {d} day(s) of sales)":
            "Vorschlag: {units} St\u00fcck  \u2248 {isk}  (= {pct} % vom Verkauf in {d} Tag(en))",
        "Quantity set to {n} (buy-order suggestion applied).":
            "Menge auf {n} gesetzt (Buy-Order-Vorschlag \u00fcbernommen).",
        "{name} added.":
            "{name} hinzugef\u00fcgt.",
        "Item not found \u2013 use the exact name.":
            "Item nicht gefunden \u2013 exakten Namen nutzen.",
        "No character selected.":
            "Kein Charakter gew\u00e4hlt.",
        "Suggested quantity ({pct} % of {d} day(s) of sales) applied for {n} items.":
            "F\u00fcr {n} Items die vorgeschlagene Menge ({pct} % vom Verkauf in {d} Tag(en)) \u00fcbernommen.",
        "Suggested quantity ({pct} % of {d} day(s) of sales, capped at ~{budget}) applied for {n} items.":
            "F\u00fcr {n} Items die vorgeschlagene Menge ({pct} % vom Verkauf in {d} Tag(en), gedeckelt auf ~{budget}) \u00fcbernommen.",
        "No suggestions available":
            "Keine Vorschl\u00e4ge vorhanden",
        "Target budget (ISK):":
            "Zielbudget (ISK):",
        "e.g. 5000000000":
            "z.B. 5000000000",
        "Optional target budget for \u201eSuggested quantity\u201c: type the "
        "full ISK amount (e.g. 5000000000) \u2013 it is shown compact "
        "afterwards (5B). When set, the daily-volume suggestion is "
        "scaled DOWN so the total cost roughly matches this budget "
        "(never scaled up). Leave empty to use the plain suggestion.":
            'Optionales Zielbudget für „Vorgeschlagene Menge“: die volle ISK-Zahl eintippen (z.B. 5000000000) – die Anzeige wechselt danach auf die Kurzform (5B). Ist ein Wert gesetzt, wird der Tagesvolumen-Vorschlag so weit HERUNTERSKALIERT, dass die Gesamtkosten ungefähr dieses Budget treffen (nie hochskaliert). Leer lassen für den normalen Vorschlag.',
        "Work-through mode on: \u201eNext\u201c opens each shopping item one after another + copies the buy-order price (you do the buying in game).":
            "Abarbeiten-Modus an: \u201eN\u00e4chste\u201c \u00f6ffnet der Reihe nach jedes Einkaufs-Item + kopiert den Buy-Order-Preis (Kauf machst du ingame).",
        "Shopping list is empty.":
            "Einkaufsliste ist leer.",
        "[{i}/{n}] {name}: market opened":
            "[{i}/{n}] {name}: Markt ge\u00f6ffnet",
        ", buy-order price {price} copied":
            ", Buy-Order-Preis {price} kopiert",
        " (no price \u2013 run \u201eLoad prices\u201c first)":
            " (kein Preis \u2013 erst \u201ePreise laden\u201c)",
        "No buy-order price available \u2013 run \u201eLoad prices\u201c first.":
            "Kein Buy-Order-Preis verf\u00fcgbar \u2013 erst \u201ePreise laden\u201c.",
        "Buy-order price {price} for {name} copied \u2013 paste it into the price field of the buy order in game (outbids the best buy by exactly one valid tick).":
            "Buy-Order-Preis {price} f\u00fcr {name} kopiert \u2013 im Spiel ins Preisfeld der Kauf-Order einf\u00fcgen (\u00fcberbietet den besten Buy um genau einen g\u00fcltigen Tick).",
        "{n} items copied to Multibuy \u2013 paste in game (CTRL+V in the Multibuy window).":
            "{n} Items ins Multibuy kopiert \u2013 ingame einf\u00fcgen (STRG+V im Multibuy-Fenster).",
        "Showing the newest {shown} of {total} transactions. Use the filters or the CSV export for the rest. (The cockpit counts all of them.)":
            "Zeige die neuesten {shown} von {total} Transaktionen. Nutze die Filter oder den CSV-Export f\u00fcr den Rest. (Das Cockpit rechnet \u00fcber alle.)",
        "{n} transactions (all shown).":
            "{n} Transaktionen (alle gezeigt).",
        "Sell":
            "Verkauf",
        "No transactions to export.":
            "Keine Transaktionen zum Exportieren.",
        "Export transactions":
            "Transaktionen exportieren",
        "\u2013 empty slot \u2013":
            "\u2013 leerer Slot \u2013",
        "Folder:":
            "Ordner:",
        "File name:":
            "Dateiname:",
        "File type:":
            "Dateityp:",
        "Saved, but NOT frozen: the plan is still loading. Press \u201eFreeze plan\u201c in a few seconds.":
            "Gespeichert, aber NICHT eingefroren: der Plan l\u00e4dt noch. Dr\u00fcck in ein paar Sekunden \u201ePlan einfrieren\u201c.",
        "One folder up":
            "Einen Ordner h\u00f6her",
        "New folder":
            "Neuer Ordner",
        "Replace file?":
            "Datei ersetzen?",
        "{name} already exists. Replace it?":
            "{name} gibt es schon. Ersetzen?",
        "CSV files (*.csv)":
            "CSV-Dateien (*.csv)",
        "Date":
            "Datum",
        "Type":
            "Typ",
        "Price/unit":
            "Preis/Stk",
        "Total":
            "Summe",
        "Item not found.":
            "Item nicht gefunden.",
        "Loading price history \u2026":
            "Lade Preisverlauf \u2026",
        "No history available (item may be traded rarely).":
            "Keine Historie verf\u00fcgbar (Item wird evtl. kaum gehandelt).",
        "Browser opened \u2013 please log in \u2026":
            "Browser ge\u00f6ffnet \u2013 bitte einloggen \u2026",
        "Refreshes wallet, transactions, assets and orders, plus live hub prices for everything you hold or have on order. The big market scan of all items only runs if it is older than 6 h.":
            "Holt Wallet, Transaktionen, Assets und Orders neu, dazu Live-Hub-Preise f\u00fcr alles, was du hast oder in Orders stehen hast. Der gro\u00dfe Markt-Scan aller Items l\u00e4uft nur, wenn er \u00e4lter als 6 h ist.",
        "{name} linked. For the new data press \u201eRefresh\u201c at the top.":
            "{name} verkn\u00fcpft. F\u00fcr die neuen Daten oben \u201eAktualisieren\u201c dr\u00fccken.",
        "{n} of your items": "{n} deiner Items",
        "{name} linked.":
            "{name} verkn\u00fcpft.",
        "Remove character?":
            "Charakter entfernen?",
        "Remove the character and its locally stored data?":
            "Charakter und seine lokal gespeicherten Daten entfernen?",
        "\u26a0 This deletes the entire local transaction history of this character. On re-linking, EVE/ESI only returns the last ~30 days \u2013 older history (and the profit calculated from it) is gone for good afterwards.":
            "\u26a0 Dabei wird die gesamte lokale Transaktions-Historie dieses Charakters gel\u00f6scht. EVE/ESI liefert beim Neu-Verkn\u00fcpfen nur die letzten ~30 Tage zur\u00fcck \u2013 \u00e4ltere Historie (und damit der daraus berechnete Gewinn) ist danach unwiederbringlich weg.",
        "\n\nAffected: {n} stored transactions.":
            "\n\nBetroffen: {n} gespeicherte Transaktionen.",
        "\n\nA backup of the database is created automatically before deleting.":
            "\n\nEs wird automatisch ein Backup der Datenbank angelegt, bevor gel\u00f6scht wird.",
        "Remove permanently":
            "Endg\u00fcltig entfernen",
        "Client ID from developers.eveonline.com":
            "Client-ID von developers.eveonline.com",
        "Off (transactions only)":
            "Aus (nur Transaktionen)",
        "On (real inventory)":
            "An (echtes Inventar)",
        "{name} {ver}. The button asks GitHub whether there is a newer version \u2013 the tool can NOT update itself, it only tells you and where to find it.":
            "{name} {ver}. Der Knopf fragt bei GitHub nach, ob es eine neuere Fassung gibt \u2013 das Tool kann sich NICHT selbst aktualisieren, es sagt dir nur Bescheid und wo du sie findest.",
        "Size not readable: ":
            "Gr\u00f6\u00dfe nicht lesbar: ",
        "Database: {size}  \u00b7  Market history: {hist} rows  \u00b7  Snapshot: {snap} items  \u00b7  Transactions: {tx} (are kept)":
            "Datenbank: {size}  \u00b7  Markt-Historie: {hist} Zeilen  \u00b7  Snapshot: {snap} Items  \u00b7  Transaktionen: {tx} (bleiben erhalten)",
        "Clear market cache":
            "Markt-Cache leeren",
        'The cached market history and the last hub scan are deleted and the database shrinks.\n\nOn the next „Market scan“ / „Load deals“ everything is reloaded automatically (slower once).\n\nTransactions, characters and shopping list are kept. Continue?':
            'Zwischengespeicherte Markt-Historie und der letzte Hub-Scan werden gelöscht und die Datenbank verkleinert.\n\nBeim nächsten „Markt-Scan“ / „Deals laden“ wird alles automatisch neu geladen (einmalig langsamer).\n\nTransaktionen, Charaktere und Einkaufsliste bleiben erhalten. Fortfahren?',
        "Cleanup error: ":
            "Aufr\u00e4um-Fehler: ",
        "Check recipes":
            "Rezepte pr\u00fcfen",
        "No recipes in the local database \u2013 run \u201eLoad SDE\u201c first.":
            "Keine Rezepte in der lokalen Datenbank \u2013 erst \u201eSDE laden\u201c ausf\u00fchren.",
        "Check failed: ":
            "Pr\u00fcfung fehlgeschlagen: ",
        "Checking recipes \u2026":
            "Rezepte pr\u00fcfen \u2026",
        'No calculated plan with build positions open – open a build plan first (an older saved plan may have to be saved again).':
            'Kein berechneter Plan mit Bau-Positionen offen – erst einen Bauplan öffnen (ein älterer gespeicherter Plan muss eventuell neu gespeichert werden).',
        "Everything is covered \u2713\n\nHangar + pipeline + your remaining runs cover the remaining need of every ingredient.\n(Calculated against the REAL current stock, not the frozen state.)":
            "Alles deckt sich \u2713\n\nLager + Pipeline + die restlichen eigenen Runs decken den Restbedarf jeder Zutat.\n(Gerechnet gegen den ECHTEN Ist-Bestand, nicht den Einfrier-Stand.)",
        "Delete old transactions":
            "Alte Transaktionen l\u00f6schen",
        "All transactions before {date} are permanently deleted.\n\nCareful: very old purchases are the cost basis (FIFO) for long-held items \u2013 their profit calculation may be incomplete afterwards. Continue?":
            "Alle Transaktionen vor {date} werden endg\u00fcltig gel\u00f6scht.\n\nAchtung: Sehr alte K\u00e4ufe sind die Kostenbasis (FIFO) f\u00fcr lange gehaltene Items \u2013 deren Gewinnberechnung kann danach unvollst\u00e4ndig sein. Fortfahren?",
        "{n} old transactions deleted.":
            "{n} alte Transaktionen gel\u00f6scht.",
        "Delete error: ":
            "L\u00f6sch-Fehler: ",
        "Reading skills & standings of {n} characters \u2026":
            "Lese Skills & Standings von {n} Charakteren \u2026",
        "Off":
            "Aus",
        "On (player structures)":
            "An (Spielerstrukturen)",
        "On (detect manufacturing-time implants)":
            "An (Fertigungszeit-Implantate erkennen)",
        "Enter this callback URL in the ESI app:  ":
            "Diese Callback-URL bei der ESI-App eintragen:  ",
        "Inventory enabled. Important: add scope esi-assets.read_assets.v1 in the app AND re-link the character for it to take effect.":
            "Inventar aktiviert. Wichtig: Scope esi-assets.read_assets.v1 in der App erg\u00e4nzen UND Charakter neu verkn\u00fcpfen, damit es wirkt.",
        "Implant detection enabled. Important: add scope esi-clones.read_implants.v1 in the app AND re-link the character for it to take effect.":
            "Implantat-Erkennung aktiviert. Wichtig: Scope esi-clones.read_implants.v1 in der App erg\u00e4nzen UND Charakter neu verkn\u00fcpfen, damit es wirkt.",
        "Settings saved.":
            "Einstellungen gespeichert.",
        "Jita scan still fresh ({age}) \u2013 cache used.":
            "Jita-Scan noch frisch ({age}) \u2013 Cache genutzt.",
        "No characters linked.":
            "Keine Charaktere verkn\u00fcpft.",
        "Client ID missing \u2013 see settings.":
            "Client-ID fehlt \u2013 bitte Einstellungen.",
        "Importing transactions + prices \u2026":
            "Importiere Transaktionen + Preise \u2026",
        "Inventory scope missing \u2013 using transactions. Add the scope in the app + re-link the character.":
            "Inventar-Scope fehlt \u2013 nutze Transaktionen. Scope in der App erg\u00e4nzen + Charakter neu verkn\u00fcpfen.",
        "\u26a0 No market snapshot \u2013 portfolio without prices. Please run \u201eMarket scan\u201c once.":
            "\u26a0 Kein Markt-Snapshot vorhanden \u2013 Portfolio ohne Preise. Bitte einmal \u201eMarkt scannen\u201c ausf\u00fchren.",
        "\u2139 Portfolio prices from the market snapshot of {h} h ago \u2013 rescan for current margins.":
            "\u2139 Portfolio-Preise aus dem Markt-Snapshot von vor {h} h \u2013 f\u00fcr aktuelle Margen neu scannen.",
        "\u26a0 Portfolio compares against \u201e{scan}\u201c (last scan) \u2013 \u201e{cur}\u201c is selected above. Run a market scan to compare against {short}.":
            "\u26a0 Portfolio vergleicht gegen \u201e{scan}\u201c (letzter Scan) \u2013 oben ist \u201e{cur}\u201c gew\u00e4hlt. Markt-Scan ausf\u00fchren, um gegen {short} zu vergleichen.",
        "Loading \u2026":
            "L\u00e4dt \u2026",
        "in build \u00b7 {n} of {ges} position(s) running":
            "im Bau \u00b7 {n} von {ges} Position(en) laufen",
        "Calculate a build plan first ( Build plan)":
            "Erst einen Bauplan berechnen ( Bauplan)",
        "Calculate a build plan first ( Build plan).":
            "Erst einen Bauplan berechnen ( Bauplan).",
        "Quantity (units)":
            "Menge (St\u00fcck)",
        "{n} units (= {r} run{s})":
            "{n} St\u00fcck (= {r} Run{s})",
        "Profit: ":
            "Gewinn: ",
        "\u2696\ufe0f Cost vs. revenue per unit \u2013 your build cost against your fixed sale price":
            "\u2696\ufe0f Kosten vs. Erl\u00f6s pro St\u00fcck \u2013 deine Baukosten gegen deinen festen Verkaufspreis",
        "ISK / unit":
            "ISK / St\u00fcck",
        "Cost/unit: ":
            "Kosten/Stk: ",
        "Revenue/unit: ":
            "Erl\u00f6s/Stk: ",
        "\u267b\ufe0f Reaction surplus % \u2013 how much material is left over from the reaction batches (less is better)":
            "\u267b\ufe0f Reaktions-Verschnitt % \u2013 wie viel Material bei den Reaktions-Chargen \u00fcbrig bleibt (weniger ist besser)",
        "Reaction surplus (%)":
            "Reaktions-\u00dcberschuss (%)",
        "Surplus: ":
            "\u00dcberschuss: ",
        "profit holds":
            "Gewinn tr\u00e4gt",
        "capital efficiency optimal":
            "Kapital-Effizienz optimal",
        "batches divide up well":
            "Chargen gehen gut auf",
        "still fully sellable at the market":
            "noch voll am Markt absetzbar",
        "RECOMMENDATION: build {qty} \xb7 profit {profit} \xb7 {cost}/unit (balanced score {score}/100)":
            "EMPFEHLUNG: {qty} bauen \u00b7 Gewinn {profit} \u00b7 {cost}/Stk (ausgewogener Score {score}/100)",
        "cargo hold fits ~{n} units per trip":
            "Frachtraum reicht f\u00fcr ~{n} St\u00fcck pro Fahrt",
        "profit keeps growing to the end of the calculated range ({qty}, ~{per}/unit) \u2013 no profit maximum within":
            "Gewinn w\u00e4chst bis ans Ende des gerechneten Bereichs ({qty}, ~{per}/Stk) \u2013 kein Gewinn-Maximum darin",
        "\u26a0 material bottlenecks from {qty}":
            "\u26a0 Material-Engp\u00e4sse ab {qty}",
        "\u26a0 does not fit in one trip":
            "\u26a0 passt nicht in eine Fahrt",
        "Revenue/unit (fixed)":
            "Erl\u00f6s/Stk (fest)",
        "Prices are frozen \u2013 unfreeze first (button \u201ePlan frozen \u2026\u201c at the top)":
            "Preise sind eingefroren \u2013 erst auftauen (Knopf \u201ePlan eingefroren \u2026\u201c oben)",
        "Flat estimate: ":
            "Flach gesch\u00e4tzt: ",
        "Order-book exact: ":
            "Orderbuch-genau: ",
        "Total markup: {pct} % ({isk})":
            "Gesamt-Aufschlag: {pct} % ({isk})",
        "Available":
            "Verf\u00fcgbar",
        "Used":
            "Genutzt",
        "Cost of this order":
            "Kosten dieser Order",
        "Total used: {isk} for {n} units \u2192 \u00d8 {avg}/unit":
            "Summe genutzt: {isk} f\u00fcr {n} St\u00fcck \u2192 \u00d8 {avg}/Stk",
        "\u26a0 order book not deep enough: {n} units missing (estimated conservatively at the most expensive price in the tool).":
            "\u26a0 Orderbuch reicht nicht: {n} St\u00fcck fehlen (im Tool konservativ zum teuersten Preis gesch\u00e4tzt).",
        "\u2705 Reactions only (from preset)":
            "\u2705 Nur Reaktionen (aus Preset)",
        "\u2705 Rigs only (from preset)":
            "\u2705 Nur Rigs (aus Preset)",
        "Run \u201eFind blueprints\u201c first.":
            "Erst \u201eBlaupausen suchen\u201c ausf\u00fchren.",
        "(just now)":
            "(gerade eben)",
        "({n} min ago)":
            "(vor {n} min)",
        "({n} h ago)":
            "(vor {n} h)",
        "({n} d ago)":
            "(vor {n} d)",
        "Last stock change":
            "Letzte Bestands\u00e4nderung",
        "EVE data from":
            "EVE-Daten von",
        "Stock (ESI): no fetch yet in this installation":
            "Bestand (ESI): noch kein Abruf in dieser Installation",
        "Stock (ESI): last checked {checked} \u00b7 changes are recorded from now on":
            "Bestand (ESI): zuletzt gepr\u00fcft {checked} \u00b7 \u00c4nderungen werden ab jetzt aufgezeichnet",
        "Stock (ESI): last checked {checked}":
            "Bestand (ESI): zuletzt gepr\u00fcft {checked}",
        "Stock (ESI): last detected change {changed} \u00b7 last checked {checked}":
            "Bestand (ESI): letzte festgestellte \u00c4nderung {changed} \u00b7 zuletzt gepr\u00fcft {checked}",
        "no sell offer at the hub":
            "kein Verkaufsangebot am Hub",
        "{p} cannot be undercut":
            "{p} nicht unterbietbar",
        "Subtract assets needed":
            "Assets abziehen n\u00f6tig",
        "can be built \u2713 \u00b7 {n} units":
            "kann gebaut werden \u2713 \u00b7 {n} Stk",
        "All ingredients for the planned runs are in stock NOW \u2013 the build job can be started right away (see run planner). Nothing to buy.":
            "Alle Zutaten f\u00fcr die geplanten Runs liegen JETZT im Bestand \u2013 der Bau-Job kann sofort gestartet werden (siehe Runplaner). Nichts zu kaufen.",
        "Stock covers part of it, the rest is BUILT per plan (see run planner) \u2013 nothing to buy here.":
            "Bestand deckt einen Teil, der Rest wird laut Plan SELBST gebaut (siehe Runplaner) \u2013 hier ist nichts zu kaufen.",
        "will be built \u00b7 {n} units":
            "wird gebaut \u00b7 {n} Stk",
        "Built entirely per plan (see run planner) \u2013 nothing to buy, no stock needed.":
            "Wird laut Plan komplett SELBST gebaut (siehe Runplaner) \u2013 nichts zu kaufen, kein Bestand n\u00f6tig.",
        "on blacklist \u2013 never built":
            "auf Blacklist \u2013 wird nie gebaut",
        "{n} units from running/finished jobs (pipeline) - they ALWAYS count, whichever source wins (job output is in no hangar).":
            "{n} Stk aus laufenden/fertigen Jobs (Pipeline) - die z\u00e4hlen IMMER dazu, egal welche Quelle gewinnt (Job-Output steht in keinem Hangar).",
        "Frozen state, merged with the live stock (max per item).":
            "Einfrier-Stand, gemischt mit dem Live-Bestand (max je Item).",
        "Stock per ESI in the chosen scope, including what is in jobs.":
            "Bestand laut ESI im gew\u00e4hlten Scope, mit dem, was in Jobs steckt.",
        "\nCurrently NOT used \u2013 the pasted stock is newer.":
            "\nGerade NICHT benutzt \u2013 die Einf\u00fcgung ist neuer.",
        "\nThis source counts right now.":
            "\nDiese Quelle z\u00e4hlt gerade.",
        "Pasted quantity (panel on the right).":
            "Eingef\u00fcgte Menge (Panel rechts).",
        "Nothing was pasted for this item.":
            "F\u00fcr dieses Item wurde nichts eingef\u00fcgt.",
        '\nSuperseded – the ESI data is fresher. To keep it anyway, tick „Keep after ESI updates“ when pasting.':
            '\nAbgelöst – die ESI-Daten sind frischer. Soll es trotzdem gelten, hake beim Einfügen „Behalten, auch nach ESI-Aktualisierung“ an.',
        "pasted":
            "eingef\u00fcgt",
        "frozen+live":
            "eingefroren+live",
        "The plan calculates with this.\nSource: ":
            "Damit rechnet der Plan.\nQuelle: ",
        "{a} of {b} materials of this category are fully covered.":
            "{a} von {b} Materialien dieser Kategorie sind vollst\u00e4ndig gedeckt.",
        "If you buy via a buy order you save compared to the sell price \u2013 but you have to wait until someone sells to you.":
            "Kaufst du \xfcber eine Buy-Order, sparst du gegen\xfcber dem Sell-Preis \u2013 aber du musst warten, bis jemand an dich verkauft.",
        "Price wars: EVE only allows prices with 4 significant digits now, the 0.01-ISK undercut is history. The minimum tick grows with the price (around 1 M ISK it is steps of 1'000). Every reprice also costs a relist fee \u2013 constant chasing eats your margin.":
            "Preisk\xe4mpfe: EVE erlaubt nur noch Preise mit 4 signifikanten Stellen, das 0,01-ISK-Unterbieten ist Geschichte. Der Mindest-Tick w\xe4chst mit dem Preis (bei ~1 Mio ISK sind es 1'000er-Schritte). Jede Neupreisung kostet zudem eine Relist-Geb\xfchr \u2013 st\xe4ndiges Nachziehen frisst deine Marge.",
        "You pay the broker fee when placing the order, the sales tax when selling. Both rise/fall with your skills and your standing.":
            "Broker Fee zahlst du beim Platzieren der Order, Sales Tax beim Verkauf. Beide steigen/sinken mit deinen Skills und deinem Standing.",
        "The Accounting skill lowers the sales tax, Broker Relations the broker fee \u2013 for frequent traders these skills pay off quickly.":
            "Accounting-Skill senkt die Sales Tax, Broker Relations die Broker Fee \u2013 f\xfcr Vielh\xe4ndler zahlen sich diese Skills schnell aus.",
        "Volume beats margin: 100 trades at 5 % profit often bring more than one trade at 50 % that sits forever.":
            "Volumen schl\xe4gt Marge: 100 Trades mit 5 % Gewinn bringen oft mehr als ein Trade mit 50 %, der ewig liegen bleibt.",
        "Watch the daily volume. A huge spread is worthless if the item only trades twice a week.":
            "Achte auf das Tagesvolumen. Ein riesiger Spread n\xfctzt nichts, wenn das Item nur zweimal pro Woche gehandelt wird.",
        "Jita is the cheapest market \u2013 but also the most contested. In outlying regions the margins are bigger, the volume smaller.":
            "Jita ist der g\xfcnstigste Markt \u2013 aber auch der umk\xe4mpfteste. In Randregionen sind die Margen gr\xf6\xdfer, das Volumen aber kleiner.",
        "Region trading: buy cheap in one hub, sell dear in another. Don't forget freight cost and risk.":
            "Region-Trading: Kaufe billig in einem Hub, verkaufe teuer in einem anderen. Frachtkosten und Risiko nicht vergessen.",
        "A single 1-ISK order can inflate a margin artificially \u2013 always check the depth of the order book, not just the best price.":
            "Ein einzelner 1-ISK-Auftrag kann eine Marge k\xfcnstlich aufbl\xe4hen \u2013 pr\xfcfe immer die Tiefe des Orderbooks, nicht nur den besten Preis.",
        "PLEX, skill injectors and ships swing heavily with patches and events. Reading the news pays off for traders.":
            "PLEX, Skill-Injektoren und Schiffe schwanken stark mit Patches und Events. News lesen lohnt sich f\xfcr Trader.",
        "Buy when others sell in panic (e.g. after a nerf), and sell into the euphoria after a buff.":
            "Kaufe, wenn andere in Panik verkaufen (z. B. nach einem Nerf), und verkaufe in die Euphorie nach einem Buff.",
        "Spread your ISK across several items. A single market can collapse overnight after a patch.":
            "Verteile dein ISK auf mehrere Items. Ein einziger Markt kann durch einen Patch \xfcber Nacht einbrechen.",
        "Buy orders tie up ISK: when placing a buy order the full amount is reserved in escrow immediately (100 % since the Margin Trading skill was removed). Plan your capital so you can cover all open orders.":
            "Buy-Orders binden ISK: Beim Stellen einer Kauf-Order wird der volle Betrag sofort im Escrow reserviert (seit der Abschaffung des Margin-Trading-Skills zu 100 %). Plane dein Kapital so, dass du alle offenen Orders decken kannst.",
        "Items with high value per m\xb3 (e.g. modules) are more efficient to transport in region trading than bulky ships.":
            "Items mit hohem Volumen pro m\xb3 (z. B. Module) sind beim Region-Trading effizienter zu transportieren als sperrige Schiffe.",
        "The median price over 30\u201390 days is a better 'normal value' than the current price \u2013 that is what swing trading is about.":
            "Der Median-Preis \xfcber 30\u201390 Tage ist ein besserer 'Normalwert' als der aktuelle Preis \u2013 darum dreht sich Swing-Trading.",
        "Patience is a trading skill: the best order is sometimes the one you don't place.":
            "Geduld ist eine Trading-F\xe4higkeit: Die beste Order ist manchmal die, die du nicht stellst.",
        'Motor Market: the first „Load deals“ per hub loads the market history fresh – that takes a few minutes once. Afterwards it is cached for 24 h and every further run is quick.':
            'Motor Market: Der erste „Deals laden“ je Hub lädt die Markthistorie frisch – das dauert einmalig ein paar Minuten. Danach ist sie 24 h zwischengespeichert und jeder weitere Lauf läuft flott.',
        "Motor Market: in the Daytrade and Swing tab choose the hub at the top (Jita, Amarr, Dodixie, Rens, Hek). After switching, run \u201eMarket scan\u201c once, then calculate.":
            "Motor Market: Im Daytrade- und Swing-Tab oben den Hub w\xe4hlen (Jita, Amarr, Dodixie, Rens, Hek). Beim Wechsel einmal \u201eMarkt-Scan\u201c, dann rechnen.",
        "Motor Market: Daytrade looks for quick buy\u2192sell flips, Swing bets on mean reversion (buy below the normal level, hold, sell higher).":
            "Motor Market: Daytrade sucht schnelle Buy\u2192Sell-Flips, Swing setzt auf Mean-Reversion (kaufen unter Normalniveau, halten, h\xf6her verkaufen).",
        "Motor Market: the column headers can be dragged to reorder and resized \u2013 arrange every table the way you need it.":
            "Motor Market: Die Spaltenk\xf6pfe lassen sich per Drag verschieben und in der Breite ziehen \u2013 ordne dir jede Tabelle so an, wie du sie brauchst.",
        'Motor Market: in Regional Trading, a click on a row fills the card „Order depth“ on the right – so you see how much is really worthwhile at the target price before a ghost order fools you.':
            'Motor Market: Im Regional Trading füllt ein Klick auf eine Zeile rechts die Karte „Order-Tiefe“ – so siehst du, wie viel sich zum Zielpreis wirklich lohnt, bevor ein Geister-Auftrag dich täuscht.',
        "Motor Market: \u201eMin \xd8 daily volume\u201c is your most important filter against shelf warmers \u2013 a huge spread is worthless if the item barely trades.":
            "Motor Market: \u201eMin \xd8-Tagesvolumen\u201c ist dein wichtigster Filter gegen Ladenh\xfcter \u2013 ein riesiger Spread n\xfctzt nichts, wenn das Item kaum gehandelt wird.",
        "Motor Market: in Regional Trading, \u201e\xd8 daily vol destination\u201c shows whether an item sells at the destination at all. Red = hardly anyone buys, better keep away.":
            "Motor Market: Im Regional-Trading zeigt \u201e\xd8 Tagesvol Ziel\u201c, ob ein Item am Zielort \xfcberhaupt verkauft wird. Rot = kauft kaum jemand, lieber Finger weg.",
        'Motor Market: add your own stations or citadels for regional trading via „+“ next to the hub – park a character with market access there and link it.':
            'Motor Market: Eigene Stationen oder Citadels fürs Regional-Trading über „+“ neben dem Hub hinzufügen – Charakter mit Marktzugang davor abstellen und verknüpfen.',
        "Motor Market: right-click on a row opens the item in the in-game market (market window must be open in game) or puts it on the shopping list.":
            "Motor Market: Rechtsklick auf eine Zeile \xf6ffnet das Item im Spiel-Markt (Marktfenster muss im Spiel offen sein) oder setzt es auf die Einkaufsliste.",
        "Motor Market: the portfolio calculates with a FIFO cost basis from your real transactions \u2013 so the profit signals match your actual purchase prices.":
            "Motor Market: Das Portfolio rechnet mit FIFO-Kostenbasis aus deinen echten Transaktionen \u2013 die Gewinn-Signale stimmen also mit deinen tats\xe4chlichen Einkaufspreisen \xfcberein.",
        "Motor Market: \u201eProfit/m\xb3\u201c matters more than plain margin in regional trading \u2013 your cargo hold is limited, not your ISK.":
            'Motor Market: „Gewinn/m³“ ist beim Regional-Trading wichtiger als die reine Marge – dein Frachtraum ist begrenzt, nicht dein ISK.',
        "Motor Market: the recipes (\u201eBelow build cost\u201c) need the SDE database once (~140 MB). Load it once, afterwards it is stored locally.":
            "Motor Market: Die Baurezepte (\u201eUnter Baukosten\u201c) brauchen einmalig die SDE-Datenbank (~140 MB). Einmal laden gen\xfcgt, danach ist sie lokal gespeichert.",
        "Scam warning: inflated buy orders. A bid far above market price lures you into selling \u2013 but the placer cancels the order as soon as you react, or it is long gone. If a buy price looks too good: check order depth and don't rely on a single dream price.":
            "Scam-Warnung: \xdcberh\xf6hte Buy-Orders. Ein Kaufgebot weit \xfcber Marktpreis lockt dich zum Verkauf \u2013 doch der Steller cancelt die Order, sobald du reagierst, oder sie ist l\xe4ngst weg. Wenn ein Kaufpreis zu sch\xf6n wirkt: Order-Tiefe pr\xfcfen und nicht auf einen einzelnen Traum-Preis verlassen.",
        "Scam warning: contract item swap. Scammers offer an expensive item but swap it for an almost identically named cheap one (e.g. blueprint instead of ship). ALWAYS check the exact item name in the contract.":
            "Scam-Warnung: Contract-Item-Swap. Betr\xfcger bieten ein teures Item an, tauschen es aber gegen ein fast gleichnamiges Billig-Item (z. B. Blaupause statt Schiff). IMMER den exakten Item-Namen im Vertrag pr\xfcfen.",
        "Scam warning: the comma trick. A contract shows \u201e10.000.000\u201c but costs \u201e100.000.000\u201c \u2013 one digit shifted. Read the price twice before accepting.":
            "Scam-Warnung: Der Komma-Trick. Ein Vertrag zeigt \u201e10.000.000\u201c, kostet aber \u201e100.000.000\u201c \u2013 ein Zeichen verschoben. Vor dem Akzeptieren den Preis zweimal lesen.",
        "Scam warning: bot price wars. In heavily contested items bots follow your price within seconds. Competing with them rarely pays \u2013 switch to niches, quieter items or other hubs.":
            "Scam-Warnung: Bot-Preisk\xe4mpfe. In stark umk\xe4mpften Items ziehen Bots ihren Preis in Sekunden nach. Gegen sie anzutreten lohnt selten \u2013 weiche auf Nischen, ruhigere Items oder andere Hubs aus.",
        "Scam warning: \u201eDouble your ISK\u201c in Jita local. Nobody doubles your money for free. It is ALWAYS a scam \u2013 ignore.":
            "Scam-Warnung: \u201eDopple deine ISK\u201c im Jita-Local. Niemand verdoppelt dein Geld geschenkt. Es ist IMMER ein Scam \u2013 ignorieren.",
        "Scam warning: sell order in the wrong place. A great price is worthless if the item sits in a hard-to-reach station or a lowsec citadel. Check the location before buying.":
            "Scam-Warnung: Sell-Order am falschen Ort. Ein super Preis n\xfctzt nichts, wenn das Item in einer schwer erreichbaren Station oder Lowsec-Citadel liegt. Standort pr\xfcfen, bevor du kaufst.",
        "Scam warning: courier contracts with absurd collateral. Hauling jobs that lure you into gate camps so you lose the cargo (and the collateral). Check route and security.":
            "Scam-Warnung: Courier-Contracts mit absurder Collateral. Hauling-Auftr\xe4ge, die dich in Gatecamps locken, damit du die Fracht (und Collateral) verlierst. Route und Sicherheit pr\xfcfen.",
        "Scam warning: artificially pumped buy orders. Someone pushes the buy price so your tool reports a \u201ebargain\u201c \u2013 and cancels as soon as you buy. Look at the order depth (ladder), not just the top price.":
            "Scam-Warnung: K\xfcnstlich hochgekaufte Buy-Orders. Jemand pumpt den Buy-Preis, damit dein Tool ein \u201eSchn\xe4ppchen\u201c meldet \u2013 und cancelt, sobald du kaufst. Order-Tiefe (Leiste) ansehen, nicht nur den Top-Preis.",
        "Fun fact: EVE Online employed real economists and publishes monthly economic reports (MER) \u2013 with money supply, inflation and trade balance like a real economy.":
            "Fun Fact: EVE Online besch\xe4ftigte echte Volkswirte und ver\xf6ffentlicht monatliche Wirtschaftsberichte (MER) \u2013 mit Geldmenge, Inflation und Handelsbilanz wie bei einer echten Volkswirtschaft.",
        "Fun fact: Jita 4-4 (Caldari Navy Assembly Plant) is by far the busiest trading place in the whole EVE universe.":
            "Fun Fact: Jita 4-4 (Caldari Navy Assembly Plant) ist der mit Abstand gesch\xe4ftigste Handelsplatz im ganzen Universum von EVE.",
        "Fun fact: Tritanium is the most traded mineral in EVE \u2013 the bread-and-butter material almost everything is built from.":
            "Fun Fact: Tritanium ist das meistgehandelte Mineral in EVE \u2013 das Brot-und-Butter-Material, aus dem fast alles gebaut wird.",
        "Fun fact: some of the biggest \u201eheists\u201c in EVE history moved values worth tens of thousands of real euros \u2013 completely legal in game.":
            "Fun Fact: Manche der gr\xf6\xdften \u201eHeists\u201c der EVE-Geschichte bewegten Werte im Gegenwert von zehntausenden echten Euro \u2013 komplett legal im Spiel.",
        "Fun fact: PLEX used to be a physical item you could lose in transport. Today it sits in a secure vault.":
            "Fun Fact: PLEX war fr\xfcher ein physisches Item, das man beim Transport verlieren konnte. Heute liegt es in einem sicheren Tresor.",
        "Fun fact: \u201eBurn Jita\u201c \u2013 player events in which attackers deliberately shut down the biggest trade hub. Even the market is not safe.":
            "Fun Fact: \u201eBurn Jita\u201c \u2013 Spieler-Events, bei denen Angreifer den gr\xf6\xdften Handelsknotenpunkt absichtlich lahmlegten. Selbst der Markt ist nicht sicher.",
        "Fun fact: through PLEX, EVE practically has an exchange rate between game time and ISK \u2013 the economy is closely tied to the real world.":
            "Fun Fact: \xdcber PLEX hat EVE praktisch einen Wechselkurs zwischen Spielzeit und ISK \u2013 die \xd6konomie ist eng mit der realen Welt verzahnt.",
        "Spread = sell price minus buy price. That is your gross profit cushion per unit before tax and broker fee come off.":
            "Spread = Sell-Preis minus Buy-Preis. Das ist dein Brutto-Gewinnpolster pro St\xfcck, bevor Steuer und Broker-Fee abgehen.",
        "Don't underestimate relist costs: every adjustment of an order costs the broker fee again. Repricing too often eats the profit.":
            "Relist-Kosten nicht untersch\xe4tzen: Jedes Anpassen einer Order kostet erneut Broker Fee. Zu h\xe4ufiges Umpreisen frisst den Gewinn.",
        "Diversify across item types AND hubs. A patch can overturn a whole market \u2013 several legs cushion that.":
            "Diversifiziere \xfcber Item-Typen UND Hubs. Ein Patch kann einen ganzen Markt umwerfen \u2013 mehrere Standbeine federn das ab.",
        "Days of stock: how long the current supply lasts at normal turnover. Low = scarcity = often rising prices.":
            "Bestandstage: Wie lange das aktuelle Angebot bei normalem Umsatz reicht. Niedrig = Knappheit = oft steigende Preise.",
        "Skill injectors and PLEX are highly liquid but low-margin and heavily contested \u2013 good for volume, bad for relaxed profits.":
            "Skill-Injektoren und PLEX sind hochliquide, aber margenschwach und stark umk\xe4mpft \u2013 gut f\xfcr Volumen, schlecht f\xfcr entspannte Gewinne.",
        "Note your real purchase prices (Motor Market does this automatically via FIFO). Without a cost basis you never know whether a sale is really a profit.":
            "Notiere dir deine echten Kaufpreise (das macht Motor Market via FIFO automatisch). Ohne Kostenbasis wei\xdft du nie, ob ein Verkauf wirklich Gewinn ist.",
        "Whoever trades in EVE instead of fighting plays the hardest PvP of the game: against other traders, bots and the psychology of the market.":
            "Wer in EVE handelt statt k\xe4mpft, spielt das h\xe4rteste PvP des Spiels: gegen andere Trader, Bots und die Psychologie des Marktes.",
        "Motor Market: the column \u201eTradability\u201c shows how reliably an item trades daily on BOTH sides. 60+ means: your buy order fills AND you get rid of it via your sell order \u2013 ideal for hourly trading.":
            "Motor Market: Die Spalte \u201eHandelbar.\u201c zeigt, wie zuverl\xe4ssig ein Item t\xe4glich an BEIDEN Seiten gehandelt wird. 60+ hei\xdft: deine Buy-Order f\xfcllt sich UND du wirst es \xfcber deine Sell-Order wieder los \u2013 ideal f\xfcrs Stunden-Trading.",
        "Motor Market: choose the mode first, then the preset \u2013 that is the core. Every mode has its own sensible presets. The fine filters on the right are just the finishing touch.":
            "Motor Market: Erst Modus w\xe4hlen, dann Preset \u2013 das ist der Kern. Jeder Modus hat eigene, sinnvolle Presets. Die Feinfilter rechts sind nur die K\xfcr.",
        "Motor Market: in the portfolio the status \u201ein market\u201c recognises that you have already listed an item \u2013 you are only waiting for the buyer, nothing to do.":
            "Motor Market: Im Portfolio erkennt der Status \u201eim Markt\u201c, dass du ein Item bereits gelistet hast \u2013 du wartest nur noch auf den K\xe4ufer, nichts zu tun.",
        "Motor Market: in the shopping list an item is locked after adding, so you don't accidentally buy twice and run into expensive sell orders.":
            "Motor Market: In der Einkaufsliste ist ein Item nach dem Hinzuf\xfcgen gesperrt, damit du nicht aus Versehen doppelt kaufst und in teure Sell-Orders l\xe4ufst.",
        "Motor Market: in the price history the dots show whether trading on a day happened at the top (at sell orders) or at the bottom (at buy orders). Both colours = the item runs on both sides = perfect for trading.":
            "Motor Market: Im Kursverlauf zeigen die Punkte, ob an einem Tag oben (an Sell-Orders) oder unten (an Buy-Orders) gehandelt wurde. Beide Farben = das Item l\xe4uft an beiden Seiten = perfekt zum Traden.",
        'Motor Market: up to 305 market orders are possible with all trading skills – the slots are your real bottleneck.':
            'Motor Market: Bis zu 305 Market-Orders sind mit allen Handels-Skills möglich – die Slots sind dein echter Engpass.',
        "Tip: the \u201eSwing Trade\u201c tab finds items below their 90-day average that return to the normal level \u2013 patient, high-margin trading.":
            "Tipp: Der Reiter \u201eSwing Trade\u201c findet Items unter ihrem 90-Tage-Schnitt, die aufs Normalniveau zur\xfcckkehren \u2013 geduldiges, margenstarkes Trading.",
        'Tip: the „Industry“ page shows which items are worth producing – sale price minus estimated build cost. A whole separate profit channel next to trading.':
            'Tipp: Die Seite „Bauen“ zeigt, welche Items sich zu produzieren lohnen – Verkaufspreis minus geschätzte Baukosten. Ein ganz eigener Gewinnkanal neben dem Handel.',
        "Tip: \u201eRegional Trading\u201c finds price differences between Jita, Amarr, Dodixie, Rens and Hek \u2013 buy cheap, sell dear, earn on the transport.":
            "Tipp: \u201eRegional Trading\u201c findet Preisunterschiede zwischen Jita, Amarr, Dodixie, Rens und Hek \u2013 kaufe billig, verkaufe teuer, verdiene am Transport.",
        "Motor Market is free. If it helps you, the developer is happy about an in-game donation \u2013 \u201e\u2665 Donate\u201c at the bottom left.":
            "Motor Market ist kostenlos. Wenn es dir hilft, freut sich der Entwickler \xfcber eine Spende ingame \u2013 \u201e\u2665 Spenden\u201c unten links.",
        "Tip: every tab targets a different type of trader \u2013 Daytrade for the active, Swing for the patient, Build for producers, Regional for logisticians. Try them all.":
            "Tipp: Jeder Reiter zielt auf einen anderen Trader-Typ \u2013 Daytrade f\xfcr Aktive, Swing f\xfcr Geduldige, Bauen f\xfcr Produzenten, Regional f\xfcr Logistiker. Probier ruhig alle aus.",
        "Tip: combine the tabs: find an undervalued item in Regional Trading, check its normal value in Swing and plan the orders in Daytrade \u2013 together they give the full picture.":
            "Tipp: Kombiniere die Reiter: Finde im Regional-Trading ein unterbewertetes Item, pr\xfcfe im Swing seinen Normalwert und plane im Daytrade die Orders \u2013 zusammen ergeben sie das volle Bild.",
        "not two-sided":
            "nicht beidseitig",
        "exit too thin":
            "Exit zu d\u00fcnn",
        "history too short":
            "Historie zu kurz",
        "not deep enough":
            "nicht tief genug",
        "implausibly deep":
            "unglaubw\u00fcrdig tief",
        "still falling":
            "noch fallend",
        "contradictory (deep + rising)":
            "widerspr\u00fcchlich (tief + steigend)",
        "no profit after fees":
            "kein Gewinn nach Geb\u00fchren",
        "expected profit % too small":
            "Gewinnerwartung % zu klein",
        "falling knife (stuck at the low for months)":
            "fallendes Messer (seit Monaten am Boden)",
        "Only {name}":
            "Nur {name}",
        "Jobs that did not load count as last seen {m} min ago.":
            "Nicht geladene Jobs z\u00e4hlen wie zuletzt gesehen (vor {m} min).",
        "Only this":
            "Nur dieses",
        "Check all":
            "Alle ankreuzen",
        "Uncheck all":
            "Alle abwählen",
        "ISK profit too small":
            "ISK-Gewinn zu klein",
        "floor = best-case producer (ME 10 \u00b7 T2 rigs \u00b7 nullsec \u00b7 own reactions) \u2013 not your own build cost":
            "Boden = Best-Case-Produzent (ME 10 \u00b7 T2-Rigs \u00b7 Nullsec \u00b7 Reaktionen selbst) \u2013 nicht deine eigenen Baukosten",
        "\u26a0 ESI limit reached \u2013 missing histories are loaded in the background, run \u201eLoad deals\u201c again shortly":
            "\u26a0 ESI-Limit erreicht \u2013 fehlende Historien werden im Hintergrund nachgeladen, gleich erneut \u201eDeals laden\u201c",
        "reloading paused: the cache pool exceeds the analysis cap ({cap}) \u2013 new fetches would add no candidates. Preset switches now run purely from the cache":
            "Nachladen pausiert: Cache-Topf liegt \u00fcber dem Analyse-Deckel ({cap}) \u2013 neue Abrufe br\u00e4chten keine zus\u00e4tzlichen Kandidaten. Preset-Wechsel laufen jetzt rein aus dem Cache",
        "newly loaded histories come free with the next scan":
            "neu geladene Historien sind ab dem n\u00e4chsten Scan gratis dabei",
        "below price-from":
            "unter Preis-ab",
        "above price-to":
            "\u00fcber Preis-bis",
        "no profit at the price really paid there":
            "kein Gewinn zu dem Preis, der dort wirklich bezahlt wird",
        "Counted with what was really paid at the destination on average in the last 30 days. The cheapest sell order there asks {p}.":
            "Gerechnet mit dem, was am Ziel in den letzten 30 Tagen im Schnitt wirklich bezahlt wurde. Die günstigste Sell-Order dort verlangt {p}.",
        "no profit (spread + fees)":
            "kein Gewinn (Spread + Geb\u00fchren)",
        "freight eats the profit":
            "Fracht frisst den Gewinn",
        "profit/m\u00b3 too small":
            "Gewinn/m\u00b3 zu klein",
        "destination demand (order book) too thin":
            "Ziel-Nachfrage (Orderbuch) zu d\u00fcnn",
        "not sold once at the destination in 30 days":
            "am Ziel in 30 Tagen kein einziges Mal verkauft",
        "{n} at the bottom: sales there not loaded yet, the next search loads more":
            "{n} ganz unten: Verk\u00e4ufe dort noch nicht geladen, die n\u00e4chste Suche l\u00e4dt mehr",
        "less than one sold per day at the destination":
            "am Ziel weniger als ein Verkauf pro Tag",
        "no sale for more than 7 days":
            "seit \u00fcber 7 Tagen kein Verkauf",
        "price at the destination far above what is paid there":
            "Preis am Ziel weit \u00fcber dem, was dort bezahlt wird",
        "no profit at the usual daily price range":
            "kein Gewinn bei der \u00fcblichen Tagesspanne",
        "{n} not shown: sales there not loaded yet, the next search loads more":
            "{n} nicht gezeigt: Verk\u00e4ufe dort noch nicht geladen, die n\u00e4chste Suche l\u00e4dt mehr",
        "destination sales (history) too small":
            "Ziel-Absatz (Historie) zu klein",
        "\u2193 falling":
            "\u2193 f\u00e4llt",
        "\u2192 sideways":
            "\u2192 seitw.",
        "\u2191 rising":
            "\u2191 steigt",
        "Carrier/Dreadnought/FAX/Titan/Supercarrier/Freighter - trading runs via contracts instead of market orders, hence separate from the normal profit table above. Does NOT run automatically with the normal search - only when expanded or in Capital mode.":
            "Carrier/Dreadnought/FAX/Titan/Supercarrier/Freighter - Handel l\u00e4uft \u00fcber Contracts statt Marktorders, daher separat von der normalen Gewinn-Tabelle oben. L\u00e4uft NICHT automatisch mit der normalen Suche mit - erst beim Aufklappen oder im Capital-Modus.",
        "Copy first for building (1 blueprint = 1 simultaneous job, the original covers one of them): ":
            "Vorher kopieren f\u00fcrs Bauen (1 Blaupause = 1 gleichzeitiger Job, das Original deckt einen davon): ",
        "With \u201eOwn T2 BPC instead of invention\u201c the invention is skipped - the decryptor no longer matters.":
            "Bei \u201eEigene T2-BPC statt Invention\u201c wird die Erfindung \u00fcbersprungen - der Decryptor spielt dann keine Rolle mehr.",
        "Your simultaneously usable science slots (in game at the bottom left of the industry window, e.g. \u201eScience jobs 4/10\u201c). Limits how many copies can really work in parallel.":
            "Deine gleichzeitig nutzbaren Wissenschafts-Slots (Ingame unten links im Industry-Fenster, z.B. \u201eScience jobs 4/10\u201c). Begrenzt, wie viele Kopien wirklich parallel arbeiten k\u00f6nnen.",
        "Owned ( frozen+live)":
            "Besitze ( eingefroren+live)",
        "Owned (ESI)":
            "Besitze (ESI)",
        "FROZEN plan: this shows max(frozen state, live stock) \u2013 NOT the raw ESI value.\nThe frozen state records what you had bought on the freeze day; anything built since is credited live.\nCan therefore be higher than your real hangar. Reset: Tools \u2192 \u201eReset frozen stock\u201c.":
            "EINGEFRORENER Plan: hier steht max(Einfrier-Stand, Live-Bestand) \u2013 NICHT der rohe ESI-Wert.\nDer Einfrier-Stand h\u00e4lt fest, was du am Einfrier-Tag gekauft hattest; seither Gebautes wird live gutgeschrieben.\nKann also h\u00f6her sein als dein echter Hangar. Zur\u00fccksetzen: Werkzeuge \u2192 \u201eEinfrier-Bestand neu setzen\u201c.",
        "Hangar stock per ESI plus what is still in running or finished jobs \u2013 only the locations/characters of the chosen stock scope.\nWhat ESI does not see, you can paste on the right.":
            "Lagerbestand laut ESI plus das, was noch in laufenden oder fertigen Jobs steckt \u2013 nur die Orte/Charaktere des gew\u00e4hlten Bestands-Scopes.\nWas ESI nicht sieht, kannst du rechts einf\u00fcgen.",
        'On the blacklist (card „Blacklist“, Recipe structure tab) – so it is NEVER built, not even with „Ignore cost – always build“. Take it off that list to make it buildable again.':
            'Auf der Blacklist (Karte „Blacklist“, Reiter Rezept-Struktur) – darum wird es NIE gebaut, auch nicht mit „Kosten ignorieren – immer bauen“. Nimm es dort von der Liste, um es wieder baubar zu machen.',
        'Not ticked in the card „Build yourself, per category“ (Recipe structure tab) – so it is bought, even with „Ignore cost – always build“. If you own the blueprint or formula, tick the category there.':
            'In der Karte „Selbst bauen je Kategorie“ (Reiter Rezept-Struktur) nicht angehakt – darum wird gekauft, auch mit „Kosten ignorieren – immer bauen“. Hast du die Blaupause oder Formel, hake die Kategorie dort an.',
        "No recipe of its own in the SDE (real raw material/commodity) - cannot be built, MUST be bought.":
            "Kein eigenes Rezept in der SDE (echter Rohstoff/Commodity) - kann nicht gebaut werden, MUSS gekauft werden.",
        "\n\u26d4 AND there is no sell order for it at the chosen hub. The price above is an estimate (ESI average), not an offer - you will not be able to buy it there.":
            "\n\u26d4 UND am gew\u00e4hlten Hub gibt es keine Sell-Order daf\u00fcr. Der Preis oben ist eine Sch\u00e4tzung (ESI-Durchschnitt), kein Angebot - du wirst es dort nicht kaufen k\u00f6nnen.",
        "There is NO sell order for this item at the chosen hub. The plan therefore builds it itself instead of planning a purchase you could not make.\nThe price in the cost is an estimate (ESI average), not an offer. As soon as someone sells at the hub again, the normal cost comparison decides.":
            "Am gew\u00e4hlten Hub gibt es KEINE Sell-Order f\u00fcr dieses Item. Der Plan baut es deshalb selbst, statt einen Kauf einzuplanen, den du nicht t\u00e4tigen k\u00f6nntest.\nDer Preis in den Kosten ist eine Sch\u00e4tzung (ESI-Durchschnitt), kein Angebot. Sobald wieder jemand am Hub verkauft, entscheidet der normale Kostenvergleich.",
        "enough \u2713 \u00b7 {n} of them in build":
            "genug \u2713 \u00b7 {n} davon in Bau",
        "Covered \u2013 but {n} units are still in running/finished jobs (pipeline) and only land in the hangar after delivery. For the SHOPPING LIST that rightly counts (nothing to rebuy!); for the JOB START it has to be delivered first and possibly moved to the build structure.":
            "Gedeckt \u2013 aber {n} Stk stecken noch in laufenden/fertigen Jobs (Pipeline) und liegen erst nach der Ablieferung im Hangar. F\u00fcr die EINKAUFSLISTE z\u00e4hlt das zu Recht mit (nichts nachkaufen!); zum JOB-START muss es erst abgeliefert und ggf. in die Bau-Struktur gebracht werden.",
        "What still has to be procured after deducting your stock (buy or build).\n":
            "Was nach Abzug deines Bestands noch beschafft werden muss (kaufen oder bauen).\n",
        "Required ":
            "Ben\u00f6tigt ",
        "Copying \u2248{d}":
            "Kopieren \u2248{d}",
        "Invention \u2248{d}":
            "Invention \u2248{d}",
        "Total (rough): {tot}   \u00b7   Reactions {react} \u2192 Components {comp} \u2192 End product {end}":
            "Gesamt (grob): {tot}   \u00b7   Reaktionen {react} \u2192 Komponenten {comp} \u2192 Endprodukt {end}",
        "\u26a0 Science skill data missing \u2013 press \u201eLoad SDE\u201c once (reload SDE), otherwise the manufacturing times are too long.":
            "\u26a0 Science-Skill-Daten fehlen \u2013 einmal \u201eSDE laden\u201c dr\u00fccken (SDE neu laden), sonst sind die Fertigungszeiten zu lang.",
        '⚠ Reaction skill not loaded – press „Load skills“ in the card „Build characters“, otherwise the reaction times are too long.':
            '⚠ Reaktions-Skill nicht geladen – in der Karte „Bau-Charaktere“ „Skills laden“ drücken, sonst sind die Reaktionszeiten zu lang.',
        "Other":
            "Sonstige",
        "T1 hull":
            "T1-H\u00fclle",
        # emm680: die drei Schluessel des alten Hand-Strich-Tooltips sind
        # seit emm674 unbenutzt (dort steht jetzt die HANDLUNG zuerst:
        # "Nothing to do - your tick counts. ..."). Sie bleiben nicht als
        # Karteileichen liegen - ein Katalog-Eintrag ohne Fundstelle ist
        # der Anfang einer falschen Uebersetzung.
        "BUY \u2013 market cheaper than building (is on the shopping list)":
            "KAUF \u2013 Markt billiger als Bauen (steht auf der Einkaufsliste)",
        "covered by PASTED stock ( Materials tab) \u2013 nothing to do":
            "durch EINGEF\u00dcGTEN Bestand gedeckt ( Materialien-Tab) \u2013 nichts zu tun",
        "covered by the pipeline (running/finished jobs) \u2013 nothing to do":
            "durch die Pipeline gedeckt (laufende/fertige Jobs) \u2013 nichts zu tun",
        "covered by ESI stock \u2013 nothing to do":
            "durch ESI-Bestand gedeckt \u2013 nichts zu tun",
        "Freight service":
            "Frachtdienst",
        "Freight service ({v} m³)":
            "Frachtdienst ({v} m³)",
        "Job cost":
            "Job-Kosten",
        "Invention (\u00d8)":
            "Invention (\u00d8)",
        "Stock (replacement cost)":
            "Bestand (Ersatzkosten)",
        "= Total build cost":
            "= Baukosten gesamt",
        "\u00f7 units":
            "\u00f7 St\u00fcck",
        "Shopping list (Jita sell)":
            "Einkaufsliste (Jita Sell)",
        "Shopping list / unit":
            "Einkaufsliste / St\u00fcck",
        # emm547: das Volumen der Liste, die der Kopier-Knopf JETZT abgibt.
        "Purchase now":
            "Einkauf jetzt",
        "Purchase now ({v} m\u00b3)":
            "Einkauf jetzt ({v} m\u00b3)",
        "Volume and freight of the list the copy button puts on your "
        "clipboard right now \u2013 today's remaining need, including the "
        "buy buffer.":
            "Volumen und Fracht der Liste, die der Kopier-Knopf JETZT in "
            "die Zwischenablage legt \u2013 der heutige Restbedarf, "
            "Einkaufs-Puffer eingerechnet.",
        "Volume of the list that \u201eCreate shopping list\u201c copies "
        "RIGHT NOW: today's remaining need plus your buy buffer - the same "
        "quantities as in that window.\n\n"
        "The rows above (material, freight service, shopping list) come "
        "from the FROZEN plan. That is why the two volumes differ once you "
        "have built part of the plan - both are correct, they answer "
        "different questions.\n\n"
        "The ISK here is only freight at your ISK/m\u00b3 rate and is NOT "
        "part of the build cost.":
            "Volumen der Liste, die \u201eEinkaufsliste erstellen\u201c "
            "GERADE JETZT kopiert: der heutige Restbedarf samt deinem "
            "Einkaufs-Puffer \u2013 dieselben Mengen wie in jenem Fenster."
            "\n\nDie Zeilen darueber (Material, Frachtdienst, "
            "Einkaufsliste) kommen aus dem EINGEFRORENEN Plan. Darum "
            "weichen die beiden Volumen voneinander ab, sobald ein Teil "
            "des Plans gebaut ist \u2013 beide sind richtig, sie "
            "antworten auf verschiedene Fragen."
            "\n\nDie ISK hier sind nur Fracht zu deinem ISK/m\u00b3-Satz "
            "und stecken NICHT in den Baukosten.",
        "\u26a0 {n} position(s) without a known volume - they count as "
        "0 m\u00b3 here.":
            "\u26a0 {n} Position(en) ohne bekanntes Volumen \u2013 sie "
            "zaehlen hier als 0 m\u00b3.",
        "Sale price / unit":
            "Verkaufspreis / Stk",
        "Gross sale proceeds":
            "Verkaufserl\u00f6s brutto",
        "\u2212 Tax + broker":
            "\u2212 Steuer + Broker",
        "\u2212 Build cost":
            "\u2212 Baukosten",
        "\u2212 Own trip":
            "\u2212 Eigene Fahrt",
        "\u2212 Extra cost":
            "\u2212 Zusatzkosten",
        "= Profit":
            "= Gewinn",
        "Profit / unit":
            "Gewinn / Stk",
        "Break-even / unit":
            "Verlustschwelle / Stk",
        "Statistical EXPECTED VALUE of the invention (required successes \u00f7 success chance) \u2013 only that belongs in the margin, otherwise every product would be priced too high.\nThe Invention tab, by contrast, shows the PURCHASE QUANTITY: the attempts for \u226575 % certainty. That number is higher \u2013 the difference is your safety buffer of datacores.":
            "Statistischer ERWARTUNGSWERT der Invention (ben\u00f6tigte Erfolge \u00f7 Erfolgschance) \u2013 nur er geh\u00f6rt in die Marge, sonst w\u00e4re jedes Produkt zu teuer gerechnet.\nDer Invention-Tab zeigt dagegen die KAUFMENGE: die Versuche f\u00fcr \u226575 % Sicherheit. Diese Zahl ist h\u00f6her \u2013 die Differenz ist dein Sicherheitspuffer an Datacores.",
        "Frozen stock set to NOW \u2013 {n} position(s) changed. Don't forget \u201eSave build plan\u201c!":
            "Einfrier-Bestand auf JETZT gesetzt \u2013 {n} Position(en) ge\u00e4ndert. \u201eBauplan speichern\u201c nicht vergessen!",
        "Not possible while the prices are frozen \u2013 the tool fetches LIVE order-book prices and would replace the pinned purchase prices. Unfreeze first (button \u201ePlan frozen \u2026\u201c at the top).":
            "Nicht m\u00f6glich, solange die Preise eingefroren sind \u2013 das Werkzeug holt LIVE-Orderbuchpreise und w\u00fcrde die festgenagelten Einkaufspreise ersetzen. Erst auftauen (Knopf \u201ePlan eingefroren \u2026\u201c oben).",
        "T1 ship hulls that serve as the invention base for T2 ships.":
            "T1-Schiffsh\u00fcllen, die als Invention-Basis f\u00fcr T2-Schiffe dienen.",
        "Fuel block blueprints for reaction/structure operation.":
            "Fuel-Block-Blaupausen f\u00fcr Reaktions-/Struktur-Betrieb.",
        "Build aids such as R.A.M. (Robotics/Starship Tech).":
            "Bau-Hilfsmittel wie R.A.M. (Robotics/Starship Tech).",
        "Components/T1 hulls/Fuel Blocks/Tools \u2013 usually fully researched T1 BPOs, unlike the end product above.\nDEFAULT is ME 10 % / TE 20 % (fully researched BPO). What you change here applies to THIS build plan and is saved with \u201eSave build plan\u201c - it is back on the next opening. A NEW build plan always starts at 10/20.\nChanges are applied automatically after a short pause.":
            "Komponenten/T1-H\u00fcllen/Fuel Blocks/Tools \u2013 i. d. R. voll ausgeforschte T1-BPOs, anders als das Endprodukt oben.\nSTANDARD ist ME 10 % / TE 20 % (voll erforschtes BPO). Was du hier \u00e4nderst, gilt f\u00fcr DIESEN Bauplan und wird mit \u201eBauplan speichern\u201c mitgesichert - beim n\u00e4chsten \u00d6ffnen steht es wieder so da. Ein NEUER Bauplan startet immer bei 10/20.\n\u00c4nderungen werden nach einer kurzen Pause automatisch \u00fcbernommen.",
        "Copies \u00d7 runs per stage (end product/components/reactions) \u2013 for this build plan only, remembered with \u201eSave build plan\u201c.":
            "Kopien \u00d7 Runs je Stufe (Endprodukt/Komponenten/Reaktionen) \u2013 nur f\u00fcr diesen Bauplan, wird mit \u201eBauplan speichern\u201c gemerkt.",
        "Build or buy?":
            "Bauen oder kaufen?",
        "Production depth":
            "Fertigungstiefe",
        "From which stage of the chain do you build yourself? Sets the category ticks below \u2013 a shortcut, not a second setting.":
            "Ab welcher Stufe der Kette baust du selbst? Setzt die Kategorie-Haken darunter \u2013 eine Abk\u00fcrzung, keine zweite Einstellung.",
        "Stage":
            "Stufe",
        "Runs needed":
            "Ben\u00f6tigte Runs",
        "Max runs/job":
            "Max Runs/Job",
        "Rec. copies":
            "Empf. Kopien",
        "Owned (BPO/BPC)":
            "Besitze (BPO/BPC)",
        "All blueprints this plan needs at the configured production depth.":
            "Alle Blaupausen, die dieser Plan bei der eingestellten Fertigungstiefe braucht.",
        "Reaction stage or component/end product.":
            "Reaktionsstufe bzw. Komponente/Endprodukt.",
        "Runs the plan needs for the current quantity \u2013 not runs you own.":
            "Runs, die der Plan f\u00fcr die aktuelle Menge braucht \u2013 nicht Runs, die du besitzt.",
        "How many runs a single job can hold at most.":
            "Wie viele Runs ein einzelner Job maximal fassen kann.",
        "Minimum number of rounds with a fully researched BPO and unlimited runs, capped at your free job slots.":
            "Minimale Wellenzahl bei voll erforschter BPO und unbegrenzten Runs, gedeckelt auf deine freien Job-Slots.",
        "Live per ESI: own BPOs (unlimited) and BPCs (limited runs, checked against the need).":
            "Live per ESI: eigene BPOs (unbegrenzt) und BPCs (begrenzte Runs, gegen den Bedarf gepr\u00fcft).",
        "Is what you own enough for this plan?":
            "Reicht dein Besitz f\u00fcr diesen Plan?",
        # ---- Kein Verkaufscharakter (emm567) ----
        "\u26a0 No sell character: character fees are not loaded, so sales tax and broker fee use the global rates from the settings ({tax} % + {broker} %). With trained skills the profit shown here is likely too low. Settings \u2192 \u201eFind the best character automatically\u201c.":
            "\u26a0 Kein Verkaufscharakter: die Geb\u00fchren der Charaktere sind nicht geladen, darum gelten f\u00fcr Sales Tax und Broker Fee die globalen S\u00e4tze aus den Einstellungen ({tax} % + {broker} %). Mit geskillten Charakteren ist der Gewinn hier vermutlich zu niedrig. Einstellungen \u2192 \u201eBesten Charakter automatisch finden\u201c.",
        # ---- ME/TE-Spalte im Blueprints-Reiter (emm561) ----
        "ME / TE":
            "ME / TE",
        "Material / time efficiency (%) of the blueprint the plan calculates with \u2013 hover a cell to see where it comes from. Rig and structure bonuses come on top and are not included here.":
            "Material- / Zeiteffizienz (%) der Blaupause, mit der der Plan rechnet \u2013 Maus auf eine Zelle zeigt, woher der Wert kommt. Rig- und Strukturboni kommen obendrauf und sind hier nicht enthalten.",
        "Reactions cannot be researched \u2013 no ME/TE.":
            "Reaktionen lassen sich nicht erforschen \u2013 kein ME/TE.",
        "your own blueprint per ESI \u2013 the worst of {n} (the plan assumes the worst one goes into the job)":
            "deine eigene Blaupause laut ESI \u2013 die schlechteste von {n} (der Plan nimmt an, dass die schlechteste in den Job geht)",
        "All planned runs of this stage are done, but a later stage needs more than is left. Open the stage: the amber line says what to start.":
            "Alle geplanten Runs dieser Stufe sind fertig, aber eine sp\u00e4tere Stufe braucht mehr, als noch da ist. Klapp die Stufe auf: die bernsteinfarbene Zeile sagt, was zu starten ist.",
        "The planned runs do not cover this - it will not arrive by itself. Start {n} more run(s) (amber line in the run planner), or tick this line to buy the missing quantity instead. Not both.":
            "Die geplanten Runs decken das nicht - es kommt nicht von selbst. Starte {n} weitere Run(s) (bernsteinfarbene Zeile im Run planner), oder setze hier den Haken und kaufe die fehlende Menge. Nicht beides.",
        "Transport volume of the whole plan:":
            "Transportvolumen des ganzen Plans:",
        "still to buy: {v} m\u00b3": "noch zu kaufen: {v} m\u00b3",
        "Purchase volume of the whole plan: {v} m\u00b3":
            "Einkaufsvolumen des ganzen Plans: {v} m\u00b3",
        "Everything this frozen plan buys, including what you already bought. \u201eStill to buy\u201c is what the shopping list of this plan holds now.":
            "Alles, was dieser eingefrorene Plan kauft, auch das schon Gekaufte. \u201eNoch zu kaufen\u201c ist das, was jetzt auf der Einkaufsliste dieses Plans steht.",
        "For these runs you are missing: {liste}": "F\u00fcr diese Runs fehlt dir: {liste}",
        "{me_te} (mixed)": "{me_te} (gemischt)",
        "Yours differ: {liste}": "Deine sind verschieden: {liste}",
        "This frozen plan was calculated with a better blueprint. For the open runs it needs more: {liste}.":
            "Dieser eingefrorene Plan wurde mit einer besseren Blaupause gerechnet. F\u00fcr die offenen Runs braucht er mehr: {liste}.",
        "Calculated for {n} run(s).":
            "Gerechnet f\u00fcr {n} Run(s).",
        "Starting the extra runs costs about {b} ISK, buying the missing quantity about {k} ISK (freight included).":
            "Die Zusatz-Runs kosten etwa {b} ISK, die fehlende Menge zu kaufen etwa {k} ISK (mit Fracht).",
        "The planned runs do not cover this. Buying the rest is cheaper than starting {n} more run(s) - it is on the shopping list. Do not start the runs as well.":
            "Die geplanten Runs reichen daf\u00fcr nicht. Den Rest zu kaufen ist g\u00fcnstiger als {n} weitere Run(s) zu starten \u2013 er steht auf der Einkaufsliste. Die Runs nicht zus\u00e4tzlich starten.",
        "Do both: start the {m} run(s) from the run planner, and buy the rest. Buying the rest is cheaper than starting {n} more run(s) on top.":
            "Beides tun: die {m} Run(s) aus dem Run planner starten und den Rest kaufen. Den Rest zu kaufen ist g\u00fcnstiger als {n} weitere Run(s) zu starten.",
        "buy \u2013 cheaper than {n} more run(s)":
            "kaufen \u2013 g\u00fcnstiger als {n} weitere Run(s)",
        "Needed for these extra runs: {liste}":
            "F\u00fcr diese Zusatz-Runs n\u00f6tig: {liste}",
        "Some of your blueprints are researched less than this plan assumed, and your stock does not cover the extra material. Buy in addition to the shopping list: {liste}.":
            "Einige deiner Blaupausen sind weniger erforscht, als dieser Plan angenommen hat, und dein Bestand deckt den Mehrbedarf nicht. Zus\u00e4tzlich zur Einkaufsliste kaufen: {liste}.",
        "calculated as fully researched (ME {m} / TE {e}) \u2013 switch in the card \u201eOther blueprints (ME/TE)\u201c":
            "als voll ausgeforscht gerechnet (ME {m} / TE {e}) \u2013 Schalter in der Karte \u201eAndere Blaupausen (ME/TE)\u201c",
        "Components, fuel blocks, tools:":
            "Komponenten, Fuel Blocks, Tools:",
        "Worst own blueprint (ESI)":
            "Schlechteste eigene Blaupause (ESI)",
        "Always fully researched (ME {m} / TE {e})":
            "Immer voll ausgeforscht (ME {m} / TE {e})",
        "Worst own blueprint: ME/TE come from your own blueprints (ESI) \u2013 per item the worst one found; without an own blueprint ME {m} / TE {e} applies.\nAlways fully researched: every component, fuel block and tool blueprint counts as ME {m} / TE {e} \u2013 if one of yours is researched less, the job needs more material in the game than the plan buys.\nHulls always use your own blueprints.":
            "Schlechteste eigene Blaupause: ME/TE kommen aus deinen eigenen Blaupausen (ESI) \u2013 je Item die schlechteste gefundene; ohne eigene Blaupause gilt ME {m} / TE {e}.\nImmer voll ausgeforscht: jede Komponenten-, Fuel-Block- und Tool-Blaupause z\u00e4hlt als ME {m} / TE {e} \u2013 ist eine von deinen weniger geforscht, braucht der Job im Spiel mehr Material, als der Plan einkauft.\nH\u00fcllen nehmen immer deine eigenen Blaupausen.",
        "Fixed: these numbers apply with \u201eAlways fully researched\u201c and wherever you own no blueprint. With \u201eWorst own blueprint (ESI)\u201c your own blueprints decide.":
            "Fest: diese Zahlen gelten bei \u201eImmer voll ausgeforscht\u201c und \u00fcberall, wo du keine Blaupause besitzt. Bei \u201eSchlechteste eigene Blaupause (ESI)\u201c entscheiden deine eigenen Blaupausen.",
        "Hulls always take ME/TE from your own blueprints (ESI, the worst one). These fields only apply to hulls you own no blueprint for.":
            "H\u00fcllen nehmen ME/TE immer aus deinen eigenen Blaupausen (ESI, die schlechteste). Diese Felder gelten nur f\u00fcr H\u00fcllen, f\u00fcr die du keine Blaupause besitzt.",
        "no own blueprint found \u2013 value from the card \u201eOther blueprints (ME/TE)\u201c":
            "keine eigene Blaupause gefunden \u2013 Wert aus der Karte \u201eAndere Blaupausen (ME/TE)\u201c",
        "category set to manual \u2013 value from the card \u201eOther blueprints (ME/TE)\u201c":
            "Kategorie steht auf manuell \u2013 Wert aus der Karte \u201eAndere Blaupausen (ME/TE)\u201c",
        "end product \u2013 the blueprint ME/TE at the top of this plan":
            "Endprodukt \u2013 die Blaupausen-ME/TE oben in diesem Plan",
        "invented T2 copy \u2013 2 % ME / 4 % TE plus decryptor":
            "erfundene T2-Kopie \u2013 2 % ME / 4 % TE plus Decryptor",
        "ME {me} % / TE {te} %: {quelle}":
            "ME {me} % / TE {te} %: {quelle}",
        "ME {v} %: {quelle}":
            "ME {v} %: {quelle}",
        "TE {v} %: {quelle}":
            "TE {v} %: {quelle}",
        "Select the hangar in game \u2192 Ctrl+C \u2192 paste here \u2192 Apply.\nExpected is ONE item per line: name, then quantity.":
            "Hangar ingame markieren \u2192 Strg+C \u2192 hier einf\u00fcgen \u2192 \u00dcbernehmen.\nErwartet wird EIN Item pro Zeile: Name, dann Menge.",
        "{ok} recognised, {bad} unknown \u2013 applied as pasted stock":
            "{ok} erkannt, {bad} unbekannt \u2013 als eingef\u00fcgter Bestand \u00fcbernommen",
        "Pasted stock cleared \u2013 the ESI stock counts again":
            "Eingef\u00fcgter Bestand geleert \u2013 es z\u00e4hlt wieder der ESI-Bestand",
        "\u26d4 {n} material(s) without ANY price \u2013 neither order book nor flat price nor average. These costs are MISSING from the total, so the build cost is too low.":
            "\u26d4 {n} Material(ien) ohne JEDEN Preis \u2013 weder Orderbuch noch Flachpreis noch Durchschnitt. Diese Kosten FEHLEN in der Summe, die Baukosten sind also zu niedrig.",
        "Structure for the invention and the character whose skills go into the success chance.":
            "Struktur f\u00fcr die Invention und der Charakter, dessen Skills in die Erfolgschance eingehen.",
        "Total cost of this build plan:":
            "Gesamtkosten dieses Bauplans:",
        "Material to BUY: ":
            "Material zu KAUFEN: ",
        "Material from STOCK: ":
            "Material aus BESTAND: ",
        "Job cost: ":
            "Jobkosten: ",
        "Invention: ":
            "Invention: ",
        "The stock deliberately counts - it once cost you ISK. Valued at REPLACEMENT COST: what it costs you to put the unit back, via the cheaper of the two ways (buy OR build yourself).":
            "Der Bestand z\u00e4hlt bewusst MIT - er hat dich einmal ISK gekostet. Bewertet zu ERSATZKOSTEN: was es dich kostet, die Einheit wieder hinzustellen, auf dem g\u00fcnstigeren der beiden Wege (kaufen ODER selbst bauen).",
        "You only have to spend fresh: ":
            "Frisch ausgeben musst du nur: ",
        
        "Undercut market: ":
            "Markt unterbieten: ",
        "no market price":
            "kein Marktpreis",
        "Target price per unit for your sell order.":
            "Zielpreis je St\u00fcck f\u00fcr deine Sell-Order.",
        "Minimum price (0 profit): ":
            "Mindestpreis (0 Gewinn): ",
        "build cost ":
            "Baukosten ",
        "transport ":
            "Transport ",
        "{n} units":
            "{n} St\u00fcck",
        "{pct} % fees":
            "{pct} % Geb\u00fchren",
        "Market (cheapest sell order): ":
            "Markt (billigste Sell-Order): ",
        "Undercut: ":
            "Unterbietung: ",
        "\u2192 You can undercut and earn ":
            "\u2192 Du kannst unterbieten und verdienst dabei ",
        " in total.":
            " gesamt.",
        "\u2192 Undercutting would only work at a LOSS. The target price stays the minimum price \u2013 so you are above the market and do not sell for now.":
            "\u2192 Unterbieten ginge nur mit VERLUST. Der Zielpreis bleibt der Mindestpreis \u2013 damit liegst du \u00fcber dem Markt und verkaufst vorerst nicht.",
        "No market price available \u2013 only the minimum price is known.":
            "Kein Marktpreis vorhanden \u2013 es steht nur der Mindestpreis fest.",
        "Plan frozen: build cost AND market price come from the freeze day \u2013 so this target price no longer changes, even if you only get to Jita in two weeks. The MARKET there may have moved since; the minimum price still applies.":
            "Plan eingefroren: Baukosten UND Marktpreis stammen vom Einfrier-Tag \u2013 dieser Zielpreis \u00e4ndert sich also nicht mehr, auch wenn du erst in zwei Wochen nach Jita kommst. Der MARKT dort kann sich inzwischen bewegt haben; der Mindestpreis gilt aber weiter.",
        "Volume of what this plan still has to buy \u2013 not of the Shopping list page.":
            "Volumen dessen, was dieser Plan noch kaufen muss \u2013 nicht der Seite Einkaufsliste.",
        "Material you own but do NOT have at the build location counts here \u2013 you still have to bring it there.":
            "Material, das du zwar besitzt, aber NICHT am Bau-Ort liegen hast, z\u00e4hlt hier mit \u2013 du musst es ja trotzdem hinbringen.",
        "Largest items:":
            "Gr\u00f6\u00dfte Posten:",
        "Loading blueprints from ESI \u2026":
            "Blaupausen werden aus ESI geladen \u2026",
        "Transport":
            "Transport",
        "End products of this bundle":
            "Endprodukte dieses B\u00fcndels",
        "Extra cost":
            "Zusatzkosten",
        "One-off amount for this build plan that is deducted from the profit \u2013 e.g. bought BPCs.":
            "Einmaliger Betrag f\u00fcr diesen Bauplan, der vom Gewinn abgezogen wird \u2013 z.B. gekaufte BPCs.",
        '⚠ no timestamp (plan from before this feature) – kept after ESI updates until you paste anew':
            '⚠ ohne Zeitstempel (Plan von vor diesem Feature) – bleibt auch nach ESI-Aktualisierungen, bis du neu einfügst',
        "only pasted stock active":
            "nur eingef\u00fcgte Best\u00e4nde aktiv",
        "superseded: ESI data is fresher \u2013 ESI counts again":
            "abgel\u00f6st: ESI-Daten sind frischer \u2013 ESI z\u00e4hlt wieder",
        "ISK/m\u00b3 x volume of the shopping list. Included in the material price (because \u201eFreight in decision\u201c is on) - the material row above shows the amount WITHOUT this markup, together both give the full material cost. Is NOT deducted from the profit again.":
            "ISK/m\u00b3 x Volumen der Einkaufsliste. Steckt im Materialpreis (weil \u201eFracht mitentscheiden\u201c an ist) - die Material-Zeile dar\u00fcber zeigt den Betrag OHNE diesen Aufschlag, zusammen ergeben beide die vollen Materialkosten. Wird NICHT zus\u00e4tzlich vom Gewinn abgezogen.",
        "No ISK/m\u00b3 rate set or \u201eFreight in decision\u201c is off.":
            "Kein ISK/m\u00b3-Satz gesetzt oder \u201eFracht mitentscheiden\u201c ist aus.",
        "{n} material(s) without volume data in the SDE \u2013 calculated with 0 m\u00b3 there":
            "{n} Material(ien) ohne Volumen-Daten in der SDE \u2013 dort mit 0 m\u00b3 gerechnet",
        "ESI loading \u2026":
            "ESI l\u00e4dt \u2026",
        "\u26a0 {n} material(s) not available at the hub in the full required depth \u2013 rest estimated conservatively at the most expensive known price.":
            "\u26a0 {n} Material(ien) am Hub nicht in voller ben\u00f6tigter Tiefe verf\u00fcgbar \u2013 Rest konservativ zum teuersten bekannten Preis gesch\u00e4tzt.",
        "\u26a0 {n} material(s) only on the shopping list at this quantity \u2013 no order book for them, calculated at the flat price.":
            "\u26a0 {n} Material(ien) erst bei dieser Menge in der Einkaufsliste \u2013 daf\u00fcr liegt kein Orderbuch vor, gerechnet zum Flachpreis.",
        "\u26a0 {n} material(s) are currently NOWHERE in the order book \u2013 valued at the CCP average price (server-wide average, not a hub price). You will probably not find them when buying in Jita.":
            "\u26a0 {n} Material(ien) liegen gerade NIRGENDS im Orderbuch \u2013 bewertet mit dem CCP-Durchschnittspreis (serverweiter Schnitt, kein Hub-Preis). Beim Einkauf in Jita wirst du sie voraussichtlich nicht finden.",
        "Sale price ({src})":
            "Verkaufspreis ({src})",
        " / unit":
            " / Stk",
        "Break-even":
            "Verlustschwelle",
        "To undercut":
            "Zum Unterbieten",
        "\u2212 Tax + broker ({pct}%)":
            "\u2212 Steuer + Broker ({pct}%)",
        "\u2212 Freight service + own trip":
            "\u2212 Frachtdienst + Eigene Fahrt",
        "per unit":
            "je St\u00fcck",
        "Both come off in the profit tooltip, not here: they belong to the plan, not to the single unit. Each row has its own input field above: \u201eFreight service\u201c (ISK/m\u00b3 \u00d7 volume), \u201eOwn trip\u201c (flat rate \u00d7 trips) and \u201eExtra cost\u201c (everything else one-off, e.g. bought BPCs).":
            "Beide gehen im Gewinn-Tooltip ab, nicht hier: sie h\u00e4ngen am Plan, nicht am einzelnen St\u00fcck. Jede Zeile hat ihr eigenes Eingabefeld oben: \u201eFrachtdienst\u201c (ISK/m\u00b3 \u00d7 Volumen), \u201eEigene Fahrt\u201c (Pauschale \u00d7 Fahrten) und \u201eZusatzkosten\u201c (alles andere Einmalige, z.B. gekaufte BPCs).",
        "The freight service is shown SEPARATELY above but counts towards the material cost (\u201eFreight in decision\u201c is on, so it takes part in the buy-or-build decision for every material). It is therefore inside the unit cost and is NOT deducted again below \u2013 the transport row only contains the flat rate per own trip.":
            "Der Frachtdienst ist oben EINZELN ausgewiesen, z\u00e4hlt aber zu den Materialkosten (\u201eFracht mitentscheiden\u201c ist an, deshalb entscheidet er bei jedem Material Kauf-oder-Bau mit). Er steckt damit in den St\u00fcckkosten und wird unten NICHT noch einmal abgezogen \u2013 die Transportzeile enth\u00e4lt nur die Pauschale je eigener Fahrt.",
        "\u26a0 Does NOT fit in one trip \u2013 {n} trips needed!":
            "\u26a0 Passt NICHT in eine Fahrt \u2013 {n} Fahrten n\u00f6tig!",
        "\u26a0 {n} ship(s) without packaged volume in the SDE \u2013 AS-FIT size used (far too large)!":
            "\u26a0 {n} Schiff/e ohne gepacktes Volumen in der SDE \u2013 AS-FIT-Gr\u00f6\u00dfe verwendet (deutlich zu gro\u00df)!",
        "\u26a0 None of your build structures is linked to a REAL EVE structure":
            "\u26a0 Keine deiner Bau-Strukturen ist mit einer ECHTEN EVE-Struktur verkn\u00fcpft",
        " \u2013 in the \u201eBuild structures only\u201c scope, therefore NO hangar stock is counted at all (only running/finished jobs).\n   Fix: Structures tab \u2192 Edit \u2192 field \u201e Real EVE structure\u201c. Immediate workaround: scope to \u201e Everywhere\u201c.":
            " \u2013 im Scope \u201eNur Bau-Strukturen\u201c wird deshalb GAR KEIN Lagerbestand gez\u00e4hlt (nur laufende/fertige Jobs).\n Abhilfe: Strukturen-Tab \u2192 Bearbeiten \u2192 Feld \u201e Echte EVE-Struktur\u201c. Sofort-Workaround: Scope auf \u201e \u00dcberall\u201c.",
        "Stock pool: {n} characters (all with role ticks)":
            "Bestand-Pool: {n} Charaktere (alle mit Rollen-H\u00e4kchen)",
        "Base frozen \xb7 intermediates BUILT since are credited live":
            "Basis eingefroren \u00b7 seither GEBAUTE Zwischenprodukte werden live gutgeschrieben",
        "ME comes from the decryptor chosen in the Invention tab (2% base + bonus) - not editable here, as an invented BPC never has a freely researched ME.":
            "ME kommt vom im Invention-Tab gew\u00e4hlten Decryptor (2% Basis + Bonus) - hier nicht editierbar, da eine invented BPC nie eine frei recherchierte ME hat.",
        "TE comes from the decryptor chosen in the Invention tab (4% base + bonus) - now also acts directly on the planned build time.":
            "TE kommt vom im Invention-Tab gew\u00e4hlten Decryptor (4% Basis + Bonus) - wirkt jetzt auch direkt auf die geplante Bauzeit.",
        "\u23f3 A job for this item is running per ESI right now.\nThis is your end product \u2013 the plan stays valid. Just check whether you really want to build MORE.":
            "\u23f3 Von diesem Item l\u00e4uft laut ESI gerade ein Job.\nDas hier ist dein Endprodukt \u2013 der Plan bleibt g\u00fcltig. Pr\u00fcfe nur, ob du wirklich ZUS\u00c4TZLICH bauen willst.",
        "\u23f3 Running per ESI right now (live jobs) \u2013 do not plan it extra.":
            "\u23f3 L\u00e4uft gerade laut ESI (Live-Jobs) \u2013 nicht extra einplanen.",
        "after \u2212{fees} fees":
            "nach \u2212{fees} Geb\u00fchren",
        "ONLY pasted stock: {n} item(s) \u2013 ESI hangar stock is OFF for this plan (job pipeline still counts)":
            "NUR eingef\u00fcgte Best\u00e4nde: {n} Item(s) \u2013 ESI-Lagerbestand ist f\u00fcr diesen Plan AUS (Job-Pipeline z\u00e4hlt weiter)",
        "{n} item(s) from PASTED stock (":
            "{n} Item(s) aus EINGEF\u00dcGTEM Bestand (",
        ", permanent":
            ", dauerhaft",
        ", newer than ESI":
            ", neuer als ESI",
        "{n} pasted item(s) SUPERSEDED \u2013 the ESI data is fresher by now, ESI counts again":
            "{n} eingef\u00fcgte Item(s) ABGEL\u00d6ST \u2013 die ESI-Daten sind inzwischen frischer, ESI z\u00e4hlt wieder",
        "Stock only from: ":
            "Bestand nur von: ",
        "\u26a0 NOT a single asset was found at the linked structures \u2013 but the characters have {n} asset rows at OTHER locations.\n   Typical causes: material sits in the CORP hangar (the character-assets endpoint does not return it \u2013 workaround: paste stock, \u201epermanent\u201c), it sits with a character WITHOUT a role tick, or the link points to a different structure_id. Details in fehler.log.":
            "\u26a0 An den verkn\u00fcpften Strukturen wurde KEIN einziges Asset gefunden \u2013 die Charaktere haben aber {n} Asset-Zeilen an ANDEREN Orten.\n   Typische Ursachen: Material liegt im CORP-Hangar (liefert der Charakter-Assets-Endpunkt nicht \u2013 Workaround: Bestand einf\u00fcgen, \u201edauerhaft\u201c), es liegt bei einem Charakter OHNE Rollen-H\u00e4kchen, oder die Verkn\u00fcpfung zeigt auf eine andere structure_id. Details in fehler.log.",
        "Reserved by: ":
            "Reserviert durch: ",
        " \u2013 {types} material types / {units} units deducted":
            " \u2013 {types} Material-Typen / {units} Stk abgezogen",
        " \u00b7 {n} units of the claim not on site yet (in transit?) \u2013 apply automatically on delivery":
            " \u00b7 {n} Stk des Anspruchs noch nicht vor Ort (unterwegs?) \u2013 greifen bei Anlieferung automatisch",
        "Assets subtracted (build structure not linked \u2013 only build/reaction characters counted) \u2013 {n} material(s) \u2713":
            "Assets abgezogen (Bau-Struktur nicht verkn\u00fcpft \u2013 nur Bau-/Reaktions-Charaktere gez\u00e4hlt) \u2013 {n} Material(ien) \u2713",
        "\u26a0 No hangar stock counted \u2013 no build structure linked (scope: build structures only)":
            "\u26a0 Kein Lager-Bestand gez\u00e4hlt \u2013 keine Bau-Struktur verkn\u00fcpft (Scope: Nur Bau-Strukturen)",
        "Assets subtracted ( ALL locations, per scope) \u2013 {n} material(s) \u2713":
            "Assets abgezogen ( ALLE Orte, per Scope gew\u00e4hlt) \u2013 {n} Material(ien) \u2713",
        "Loading assets \u2026":
            "Assets laden \u2026",
        "\u21a9 Removed from the blacklist: ":
            "\u21a9 Von der Blacklist genommen: ",
        "Other reactions":
            "Sonstige Reaktionen",
        "Tools (R.A.M. etc.)":
            "Tools (R.A.M. u. \u00c4.)",
        "SDE group 'Intermediate Materials'. Examples: Titanium Chromide, Crystallite Alloy, Fernite Alloy, Rolled Tungsten Alloy. Mostly stage-1 reactions (product goes into further reactions).":
            "SDE-Gruppe 'Intermediate Materials'. Beispiele: Titanium Chromide, Crystallite Alloy, Fernite Alloy, Rolled Tungsten Alloy. Meist Stufe-1-Reaktionen (Produkt geht in weitere Reaktionen).",
        "SDE group 'Composite'. Examples: Crystalline Carbonide, Titanium Carbide, Tungsten Carbide, Fernite Carbide, Sylramic Fibers, Fullerides. Mostly stage 2 (goes directly into the build).":
            "SDE-Gruppe 'Composite'. Beispiele: Crystalline Carbonide, Titanium Carbide, Tungsten Carbide, Fernite Carbide, Sylramic Fibers, Fullerides. Meist Stufe-2 (geht direkt in den Bau).",
        "SDE group 'Hybrid Polymers' (for T3). Examples: Fulleroferrocene, PPD Fullerene Fibers, Methanofullerene.":
            "SDE-Gruppe 'Hybrid Polymers' (f\u00fcr T3). Beispiele: Fulleroferrocene, PPD Fullerene Fibers, Methanofullerene.",
        "SDE group 'Biochemical Material' (booster/drug materials). Examples: Pure Standard/Improved Blue Pill Booster, Crash Booster, Frentix Booster.":
            "SDE-Gruppe 'Biochemical Material' (Booster-/Drogen-Materialien). Beispiele: Pure Standard/Improved Blue Pill Booster, Crash Booster, Frentix Booster.",
        "SDE group 'Molecular-Forged Materials'. Examples: Meta-Operant / Hypnagogic / Axosomatic Neurolink Enhancer (neurolink materials for faction/structure stuff).":
            "SDE-Gruppe 'Molecular-Forged Materials'. Beispiele: Meta-Operant / Hypnagogic / Axosomatic Neurolink Enhancer (Neurolink-Materialien f\u00fcr Faction-/Structure-Kram).",
        "SDE group 'Unrefined Mineral'. Examples: Unrefined Tritanium, Unrefined Pyerite, Unrefined Mexallon, Unrefined Isogen (precursors from the mineral reprocessing branch).":
            "SDE-Gruppe 'Unrefined Mineral'. Beispiele: Unrefined Tritanium, Unrefined Pyerite, Unrefined Mexallon, Unrefined Isogen (Vorstufen aus dem Mineral-Reprocessing-Zweig).",
        "Catch-all category: all remaining reactions that fit none of the SDE groups above.":
            "Auffang-Kategorie: alle \u00fcbrigen Reaktionen, die in keine der obigen SDE-Gruppen passen.",
        "T2 build components. Examples: Nanoelectrical Microprocessor, Fusion Thruster, Radar Sensor Cluster. Market: Manufacture & Research \u2192 Components.":
            "T2-Baukomponenten. Beispiele: Nanoelectrical Microprocessor, Fusion Thruster, Radar Sensor Cluster. Markt: Manufacture & Research \u2192 Components.",
        "Capital components. Examples: Capital Armor Plate, Capital Power Core, Capital Construction Parts. Market: Components \u2192 Capital.":
            "Capital-Komponenten. Beispiele: Capital Armor Plate, Capital Power Core, Capital Construction Parts. Markt: Components \u2192 Capital.",
        "T2 capital components. Example: Capital Nanoelectrical Microprocessor.":
            "T2-Capital-Komponenten. Beispiel: Capital Nanoelectrical Microprocessor.",
        "Hybrid Tech Components (T3 subsystem parts).":
            "Hybrid Tech Components (T3-Subsystem-Bauteile).",
        "Tech I ships that serve as the base for T2 (e.g. Amarr Cruiser for a HAC). Market: Ships. Blacklist them if you already have them.":
            "Tech-I-Schiffe, die als Basis f\u00fcr T2 dienen (z. B. Amarr Cruiser f\u00fcr einen HAC). Markt: Ships. Blacklisten, wenn du sie schon hast.",
        "Fuel Blocks (Nitrogen/Hydrogen/Oxygen/Helium). Market: Fuel Blocks. For reaction/structure operation.":
            "Fuel Blocks (Nitrogen/Hydrogen/Oxygen/Helium). Markt: Fuel Blocks. F\u00fcr Reaktions-/Struktur-Betrieb.",
        "Build aids such as R.A.M.- Robotics / Starship Tech. Market: Manufacture & Research \u2192 Tools.":
            "Bau-Hilfsmittel wie R.A.M.- Robotics / Starship Tech. Markt: Manufacture & Research \u2192 Tools.",
        "Catch-all: remaining self-buildable T1 stuff (modules/rigs) you prefer to buy.":
            "Auffang: \u00fcbrige selbst-baubare T1-Sachen (Module/Rigs), die du lieber kaufst.",
        "From which stage do you build yourself?":
            "Ab welcher Stufe baust du selbst?",
        "Component":
            "Komponente",
        "Reaction":
            "Reaktion",
        "Minerals":
            "Mineralien",
        "Moon materials":
            "Mond-Materialien",
        "Raw materials":
            "Rohstoffe",
        "not resolved yet":
            "noch nicht aufgel\u00f6st",
        "For components and fuel (manufacturing)":
            "F\u00fcr Komponenten und Fuel (Fertigung)",
        "For the end product (manufacturing)":
            "F\u00fcr das Endprodukt (Fertigung)",
        "Comp":
            "Komp",
        "End":
            "Ende",
        "On your blacklist: the plan neither builds nor buys this item.":
            "Auf deiner Blacklist: der Plan baut und kauft dieses Item nicht.",
        "Every run of this item is built or running. Nothing left to do.":
            "Alle Runs dieses Items sind gebaut oder laufen. Nichts mehr zu tun.",
        "Your blueprints are not read from ESI yet. Until then this row is unknown, not missing.":
            "Deine Blaupausen sind noch nicht aus ESI gelesen. Bis dahin ist diese Zeile unbekannt, nicht fehlend.",
        "You do not own this T2 copy yet. The plan makes it by invention from the T1 original.":
            "Diese T2-Kopie besitzt du noch nicht. Der Plan stellt sie per Invention aus dem T1-Original her.",
        "You own the original: unlimited runs. Nothing to do.":
            "Du besitzt das Original: unbegrenzte Runs. Nichts zu tun.",
        "No original, but your copies carry enough runs for this plan.":
            "Kein Original, aber deine Kopien haben genug Runs f\u00fcr diesen Plan.",
        "Yours, but sitting in a job right now. Free again when the job is delivered.":
            "Geh\u00f6rt dir, steckt aber gerade in einem Job. Wieder frei, sobald der Job abgeliefert ist.",
        "Yours, but inside an open contract. It counts again once the contract is accepted or cancelled.":
            "Geh\u00f6rt dir, liegt aber in einem offenen Vertrag. Z\u00e4hlt wieder, sobald der Vertrag angenommen oder abgebrochen ist.",
        "Yours, but not at a linked build structure. Move it there or link that structure.":
            "Geh\u00f6rt dir, liegt aber nicht an einer verkn\u00fcpften Baustruktur. Bring sie dorthin oder verkn\u00fcpfe die Struktur.",
        "\u26a0 Blueprints of {n} character(s) could not be read \u2013 they are missing here. Load again.":
            "\u26a0 Blaupausen von {n} Charakter(en) konnten nicht gelesen werden \u2013 sie fehlen hier. Lade noch einmal.",
        "Could not be read: {names}":
            "Nicht lesbar: {names}",
        "The blueprints of these characters could not be read. The row is unknown, not missing.":
            "Die Blaupausen dieser Charaktere konnten nicht gelesen werden. Die Zeile ist unbekannt, nicht fehlend.",
        "No original. Your copies carry {have} runs, the plan needs {need}. Get a copy with the missing runs or buy the original.":
            "Kein Original. Deine Kopien haben {have} Runs, der Plan braucht {need}. Besorge eine Kopie mit den fehlenden Runs oder kaufe das Original.",
        "You own neither an original nor a copy. Buy or copy {n} before you start.":
            "Du besitzt weder Original noch Kopie. Kaufe oder kopiere {n}, bevor du startest.",
        "For reactions":
            "F\u00fcr Reaktionen",
        "For invention":
            "F\u00fcr Invention",
        "For copying":
            "F\u00fcr Kopieren",
        "End product only":
            "Nur das Endprodukt",
        "All components AND reactions are bought. Little effort, smallest margin.":
            "Alle Komponenten UND Reaktionen werden gekauft. Wenig Aufwand, kleinste Marge.",
        "From components":
            "Ab Komponenten",
        "You build components and tools (incl. R.A.M.) yourself, you buy all reactions and fuel blocks.":
            "Komponenten und Tools (inkl. R.A.M.) baust du selbst, alle Reaktionen und Fuel Blocks kaufst du.",
        "From composite reactions":
            "Ab Composite-Reaktionen",
        "Composite reactions and fuel blocks yourself as well. You only buy the intermediate reactions.":
            "Zus\u00e4tzlich Composite-Reaktionen und Fuel Blocks selbst. Nur die Intermediate Reactions kaufst du zu.",
        "From intermediate reactions":
            "Ab Intermediate-Reaktionen",
        "The complete chain from the intermediate reactions to the end product. Largest margin, most work.":
            "Die komplette Kette von den Intermediate Reactions bis zum Endprodukt. Gr\u00f6\u00dfte Marge, meiste Arbeit.",
        "no contract price":
            "kein Contract-Preis",
        "cost uncertain":
            "Kosten unsicher",
        "demand unknown":
            "Absatz unbekannt",
        # Daytrade-Bewertungsbalken (emm812): Spalten-Tooltip + Balken-Tooltip.
        "Rating: the same combined quality the list is ranked by \u2013 "
        "expected profit, weighted by tradability, competition and "
        "buy-side fill. A caveat (hard to trade, buy order rarely "
        "fills, far above normal) beats a good number.":
            "Bewertung: dieselbe kombinierte Qualit\u00e4t, nach der die Liste "
            "sortiert ist \u2013 erwarteter Gewinn, gewichtet mit Handelbarkeit, "
            "Konkurrenz und Buy-F\u00fcllung. Ein Vorbehalt (schwer handelbar, "
            "Kauforder f\u00fcllt selten, weit \u00fcber Normal) schl\u00e4gt eine gute "
            "Zahl.",
        # Swing-Bewertungsbalken (emm814): Spalten-Tooltip + Balken-Tooltip.
        "Rating: the same combined quality the list is ranked by \u2013 "
        "discount and expected recovery profit, weighted by trend "
        "safety, reliability and resale volume. A caveat (still "
        "falling, suspected dump) beats a good number.":
            "Bewertung: dieselbe kombinierte Qualit\u00e4t, nach der die Liste "
            "sortiert ist \u2013 Rabatt und erwarteter Erholungs-Gewinn, "
            "gewichtet mit Trend-Sicherheit, Verl\u00e4sslichkeit und "
            "Wiederverkaufs-Volumen. Ein Vorbehalt (f\u00e4llt noch, "
            "Dump-Verdacht) schl\u00e4gt eine gute Zahl.",
        "suspected dump":
            "Dump-Verdacht",
        # Regional-Bewertungsbalken (emm815).
        # Runplaner: gedeckte Zeile (emm820).
        "This line is already covered (delivered or in build) - nothing left to copy or start here. The run count stays as a record of what was planned.":
            "Diese Zeile ist bereits gedeckt (geliefert oder in Bau) - hier gibt es nichts mehr zu kopieren oder zu starten. Die Run-Zahl bleibt als Beleg daf\u00fcr stehen, was geplant war.",
        "hardly traded there":
            "Ziel kaum gehandelt",
        "price estimated":
            "Zielpreis geschätzt",
        "thin market":
            "d\u00fcnner Markt",
        "clearly worth it":
            "lohnt sich klar",
        "solid":
            "solide",
        "tight":
            "knapp",
        "Price histories: {i} of {n}":
            "Preisverl\u00e4ufe: {i} von {n}",
        " \u00b7 about {m} min left":
            " \u00b7 noch etwa {m} Min.",
        " \u00b7 almost done":
            " \u00b7 gleich fertig",
        "Undervalued":
            "Unterbewertet",
        "Bargain":
            "Schn\u00e4ppchen",
        "Build":
            "Bau",
        "{n} hits calculated without invention cost: own BPCs/BPOs on hand.":
            "{n} Treffer ohne Invention-Kosten gerechnet: eigene BPCs/BPOs vorhanden.",
        "nothing pasted yet":
            "noch nichts eingef\u00fcgt",
        "pasted {n} min ago":
            "eingef\u00fcgt vor {n} min",
        "pasted {h} h ago":
            "eingef\u00fcgt vor {h} h",
        "pasted {d} days ago":
            "eingef\u00fcgt vor {d} Tagen",
        "Category: ":
            "Kategorie: ",
        "Quantity held (real inventory, if enabled).":
            "Gehaltene Menge (echtes Inventar, falls aktiviert).",
        "Average purchase price of the units you currently hold (FIFO). "
        "Includes the broker fee of your own buy orders: placing the "
        "order and the known price changes.":
            "Durchschnittlicher Kaufpreis deiner aktuell gehaltenen St\u00fcck (FIFO). "
            "Enth\u00e4lt die Broker Fee deiner eigenen Kauf-Orders: das Aufgeben "
            "und die bekannten Preis\u00e4nderungen.",
        "Date of the oldest purchase still held.":
            "Datum des \u00e4ltesten noch gehaltenen Kaufs.",
        "Current sell price at the hub chosen at the top.":
            "Aktueller Verkaufspreis am oben gew\u00e4hlten Hub.",
        "Net proceeds per unit after tax + broker.":
            "Netto-Erl\u00f6s pro St\u00fcck nach Steuer + Broker.",
        "Margin against your purchase price.":
            "Marge gegen\u00fcber deinem Kaufpreis.",
        "Six states: in market (order running) \u00b7 SELL (net margin above your target margin) \u00b7 hold (margin below target or no hub price \u2013 wait) \u00b7 no purchase price (MoMa does not know what you paid, so it cannot advise; changes by itself once a purchase shows up in your wallet) \u00b7 estimated cost (only the year average is known, marked \u201e~\u201c) \u00b7 build material (one of your frozen build plans still needs it). The reason is in the cell's tooltip.":
            "Sechs Zust\u00e4nde: im Markt (Order l\u00e4uft) \u00b7 VERKAUFEN (Netto-Marge \u00fcber deiner Ziel-Marge) \u00b7 Halten (Marge unter Ziel oder kein Hub-Preis \u2013 warten) \u00b7 ohne Einkaufspreis (MoMa kennt deinen Einkauf nicht und kann nichts raten; \u00e4ndert sich von selbst, sobald ein Kauf in deiner Wallet auftaucht) \u00b7 Einkauf gesch\u00e4tzt (nur der Jahresschnitt ist bekannt, mit \u201e~\u201c markiert) \u00b7 Bau-Material (ein eingefrorener Bauplan braucht es noch). Der Grund steht im Tooltip der Zelle.",
        "Your open market orders for this item: \u201eBuy\u201c = you have a buy order running, \u201eSell\u201c = a sell order is listed.":
            "Deine offenen Market-Orders f\u00fcr dieses Item: \u201eBuy\u201c = du hast eine Kauf-Order laufen, \u201eSell\u201c = eine Verkaufs-Order ist gelistet.",
        "\u00d8 purchase plus estimated broker fees from adjusting your buy orders (\u201eOrder update\u201c, work-through mode) - separate, estimated extra column, does NOT change the normal \u00d8 purchase. \u201e\u2014\u201c = no adjustments recorded (or \u00d8 purchase unknown).":
            "\u00d8-Kauf plus gesch\u00e4tzte Broker-Geb\u00fchren aus dem Nachbessern deiner Buy-Orders (\u201eOrder-Update\u201c, Abarbeiten-Modus) - separate, gesch\u00e4tzte Zusatzspalte, ver\u00e4ndert NICHT den normalen \u00d8-Kauf. \u201e\u2014\u201c = keine Nachbesserungen erfasst (oder \u00d8-Kauf unbekannt).",
        "Price of your actually open sell order for this item (\u201e Load sell-order prices\u201c above) - green = you sell at a profit above your \xd8 purchase, red = at a loss or at best break-even. \u201e\u2014\u201c = no open sell order detected (or not loaded yet).":
            "Preis deiner tats\u00e4chlich offenen Sell-Order f\u00fcr dieses Item (\u201e Verkaufsorder-Preise laden\u201c oben) - Gr\u00fcn = du verkaufst dabei mit Gewinn \u00fcber deinem \u00d8-Kauf, Rot = mit Verlust oder h\u00f6chstens Kostendeckung. \u201e\u2014\u201c = keine offene Sell-Order erkannt (oder noch nicht geladen).",
        "Highest current buy-order price in Jita.":
            "H\u00f6chster aktueller Kauf-Order-Preis in Jita.",
        "Lowest current sell-order price in Jita.":
            "Niedrigster aktueller Verkaufs-Order-Preis in Jita.",
        "Average price over the time window.":
            "Durchschnittspreis \u00fcber das Zeitfenster.",
        "How far the price is below \u00d8 / below build cost, or the drop.":
            "Wie weit der Preis unter \u00d8 / unter Baukosten liegt bzw. der Drop.",
        "Estimated production cost per unit (relative).":
            "Gesch\u00e4tzte Produktionskosten pro St\u00fcck (relativ).",
        "Profit per unit after fees (flip only).":
            "Gewinn pro St\u00fcck nach Geb\u00fchren (nur Flip).",
        "Return on the ISK invested (flip only).":
            "Rendite auf das eingesetzte ISK (nur Flip).",
        "Average units traded per day.":
            "Durchschnittlich gehandelte St\u00fcck pro Tag.",
        "Price swing (high/low) in the time window.":
            "Preisschwankung (Hoch/Tief) im Zeitfenster.",
        "Days of stock: how long the supply lasts.":
            "Bestandstage: wie lange der Bestand reicht.",
        "Profit per day = profit/unit \u00d7 daily volume.":
            "Gewinn pro Tag = Gewinn/Stk \u00d7 Tagesvolumen.",
        "Price trend: falling / sideways / rising.":
            "Preistrend: f\u00e4llt / seitw\u00e4rts / steigt.",
        "Normal level the item should return to.":
            "Normalniveau, auf das das Item zur\u00fcckkehren d\u00fcrfte.",
        "Expected profit on return to the normal level (after fees).":
            "Erwarteter Gewinn bei R\u00fcckkehr aufs Normalniveau (nach Geb\u00fchren).",
        "Competition: number of competing orders on the busier side. Few = you hold the top order more easily.":
            "Konkurrenz: Anzahl konkurrierender Orders auf der st\u00e4rker besetzten Seite. Wenig = du h\u00e4ltst leichter die Top-Order.",
        "Takeable/day: your realistic profit per day. Half the daily volume (every unit is bought and sold), shared with the competition, at the usual daily spread.":
            "Einnehmbar/Tag: dein realistischer Gewinn je Tag. Das halbe Tagesvolumen (jedes Stück wird gekauft und verkauft), geteilt mit der Konkurrenz, zur üblichen Tagesspanne.",
        "Best deals":
            "Beste Deals",
        "Best deals per day":
            "Beste Deals pro Tag",
        "{name}\nClick: shows this deal in the list.":
            "{name}\nKlick: zeigt diesen Deal in der Liste.",
        "Fills up once the list is loaded.":
            "Füllt sich, sobald die Liste geladen ist.",
        "Margin {m} %":
            "Marge {m} %",
        "Tradability {ts} · {n}/day":
            "Handelbar {ts} · {n}/Tag",
        "Right now no deal in this list is good in everything: rating, tradability, volume and margin.":
            "Gerade ist kein Deal in dieser Liste in allem gut: Bewertung, Handelbarkeit, Volumen und Marge.",
        "Once per deal, not per day: the buy orders are gone then.":
            "Einmalig, nicht pro Tag: Die Kauf-Orders sind danach weg.",
        "Everything the buy orders at the destination take, bought order by order at the source, after sales tax and freight.":
            "Alles, was die Kauf-Orders am Ziel nehmen, an der Quelle Order für Order eingekauft, nach Sales Tax und Fracht.",
        "With {p} % of the daily sales at the destination.":
            "Mit {p} % der täglichen Verkäufe am Ziel.",
        "Profit per day after freight and fees, never with more than the usual price at the destination. You buy {p} % of what it sells in {d} day(s) (your setting in the shopping list), order by order at the source.\nOnly deals with a good rating, tradability from 55, at least 10 % margin and 20 million ISK of trade per day.":
            "Gewinn pro Tag nach Fracht und Gebühren, nie mit mehr als dem üblichen Preis am Ziel. Du kaufst {p} % von dem, was dort in {d} Tag(en) verkauft wird (deine Einstellung in der Einkaufsliste), an der Quelle Order für Order.\nNur Deals mit guter Bewertung, Handelbarkeit ab 55, mindestens 10 % Marge und 20 Millionen ISK Handel pro Tag.",
        "Your realistic share per day, after fees. The margin counts the usual daily spread, so it can be lower than in the list.":
            "Dein realistischer Anteil pro Tag, nach Gebühren. Die Marge zählt die übliche Tagesspanne, darum kann sie kleiner sein als in der Liste.",
        "Every unit is traded twice (you buy it, you sell it), so half the daily volume counts, shared with the competing orders and with the usual daily spread.\nOnly deals with a good rating, tradability from 55, at least 6 % margin, 50 units and 20 million ISK of trade per day.":
            "Jedes Stück wird zweimal gehandelt (du kaufst es, du verkaufst es), also zählt das halbe Tagesvolumen, geteilt mit den anderen Orders und mit der üblichen Tagesspanne.\nNur Deals mit guter Bewertung, Handelbarkeit ab 55, mindestens 6 % Marge, 50 Stück und 20 Millionen ISK Handel pro Tag.",
        "Expected gain when the price is back to normal.":
            "Erwarteter Gewinn, wenn der Preis wieder normal ist.",
        "In percent, at the average price for the quantity the Shopping list would suggest.\nOnly deals with a good rating, tradability from 55, at least 10 % expected profit, 50 units and 20 million ISK of trade per day. Items that needed more than 60 days to recover before are left out.":
            "In Prozent, zum Durchschnittspreis für die Menge, die die Einkaufsliste vorschlagen würde.\nNur Deals mit guter Bewertung, Handelbarkeit ab 55, mindestens 10 % erwartetem Gewinn, 50 Stück und 20 Millionen ISK Handel pro Tag. Items, die früher mehr als 60 Tage zur Erholung brauchten, fehlen.",
        "Profit if you sell everything at the usual price.":
            "Gewinn, wenn du alles zum üblichen Preis verkaufst.",
        "After fees. Counted is only what sells within a week, and never with more than the average price of the last 30 days. Rigs in ships count as lost.\nOnly contracts with at least 10 % profit and tradability from 55.":
            "Nach Gebühren. Gezählt wird nur, was sich in einer Woche verkauft, und nie mit mehr als dem Durchschnittspreis der letzten 30 Tage. Rigs in Schiffen gelten als verloren.\nNur Verträge mit mindestens 10 % Gewinn und Handelbarkeit ab 55.",
        "Only deals with a good rating, tradability, volume and margin. A click takes you to the deal and selects it.":
            "Nur Deals mit guter Bewertung, Handelbarkeit, Volumen und Marge. Ein Klick führt dich zum Deal und wählt ihn aus.",
        "Tradability (0\u2013100): how reliably the item trades daily on BOTH sides \u2013 your buy order fills AND you get rid of it via your sell order. From active trading days, transactions/day and the daily price range. 60+ = ideal for day/hourly trading, 35+ usable.":
            "Handelbarkeit (0\u2013100): wie zuverl\u00e4ssig das Item t\u00e4glich an BEIDEN Seiten gehandelt wird \u2013 deine Buy-Order f\u00fcllt sich UND du wirst es \u00fcber deine Sell-Order wieder los. Aus aktiven Handelstagen, Transaktionen/Tag und der t\u00e4glichen Preisspanne. 60+ = ideal f\u00fcrs Day-/Stunden-Trading, 35+ brauchbar.",
        "Capital efficiency (% per day): realistic daily profit divided by the tied-up capital. Shows how hard your ISK works \u2013 2 %/day on tied-up capital beats a larger absolute profit that ties up ten times the ISK.":
            "Kapital-Effizienz (% pro Tag): realistischer Tagesgewinn geteilt durch das gebundene Kapital. Zeigt, wie hart dein ISK arbeitet \u2013 2 %/Tag auf gebundenes Kapital schl\u00e4gt einen gr\u00f6\u00dferen absoluten Gewinn, der das Zehnfache an ISK bindet.",
        "What one unit costs you on average when you buy the quantity the Shopping list would suggest \u2013 not only the cheapest order.":
            "Was dich ein Stück im Schnitt kostet, wenn du die Menge kaufst, die die Einkaufsliste vorschlagen würde \u2013 nicht nur die billigste Order.",
        "Price of the single cheapest order. Run \u201eMarket scan\u201c again to get the price for a useful quantity.":
            "Preis der einen billigsten Order. Starte den \u201eMarkt-Scan\u201c neu, dann steht hier der Preis für eine brauchbare Menge.",
        "Average price per unit if you buy {n} units \u2013 about what \u201eSuggested quantity\u201c in the Shopping list takes ({p} % of {d} day(s) of sales).\nCheapest single order: {b} ISK. After changing the quantity settings, load the deals again.":
            "Durchschnittspreis je Stück, wenn du {n} Stück kaufst \u2013 etwa so viel nimmt \u201eMenge vorschlagen\u201c in der Einkaufsliste ({p} % vom Verkauf von {d} Tag(en)).\nBilligste einzelne Order: {b} ISK. Hast du die Mengen-Einstellung geändert, lade die Deals neu.",
        "\u26a0 Run \u201eMarket scan\u201c once: only the cheapest order is known so far.":
            "\u26a0 Starte einmal den \u201eMarkt-Scan\u201c: bisher ist nur die billigste Order bekannt.",
        "only a few units at the low price": "nur wenige Stück zum tiefen Preis",
        "Normal level (median) \u2013 target price on return.":
            "Normalniveau (Median) \u2013 Zielpreis bei R\u00fcckkehr.",
        "How far the item is currently below normal.":
            "Wie weit das Item gerade unter Normal liegt.",
        "Price trend: sideways/rising good, falling avoided.":
            "Preistrend: seitw\u00e4rts/steigend gut, fallend gemieden.",
        "Expected profit per unit after fees on return.":
            "Erwarteter Gewinn pro St\u00fcck nach Geb\u00fchren bei R\u00fcckkehr.",
        "Expected profit in % on return to the normal level.":
            "Erwarteter Gewinn in % bei R\u00fcckkehr aufs Normalniveau.",
        "Estimate of how much trading happens at SELL orders (high = your sell order fills well; low = almost everything trades at buy orders, your sell order sits).":
            "Sch\u00e4tzung, wie viel Handel an SELL-Orders l\u00e4uft (hoch = deine Verkaufs-Order f\u00fcllt sich gut; niedrig = es wird fast nur an Buy-Orders gehandelt, deine Sell-Order bleibt liegen).",
        "Profit per unit after fees.":
            "Gewinn pro St\u00fcck nach Geb\u00fchren.",
        "Profit margin in % on the purchase price.":
            "Gewinnspanne in % auf den Kaufpreis.",
        "Profit per m\u00b3 of cargo hold \u2013 important for hauling.":
            "Gewinn pro m\u00b3 Frachtraum \u2013 wichtig f\u00fcrs Transportieren.",
        "Volume per unit in m\u00b3 (packaged).":
            "Volumen pro St\u00fcck in m\u00b3 (verpackt).",
        "Demand at the destination NOW: units on open buy orders (snapshot). With \u201eImmediate to buy order\u201c only the units that still make a profit.":
            "Nachfrage im Ziel JETZT: St\u00fcck auf offenen Buy-Orders (Momentaufnahme). Bei \u201eSofort an Buy-Order\u201c nur die St\u00fccke, die noch Gewinn bringen.",
        "Plus {isk} freight and buy fees per unit.":
            "Dazu {isk} Fracht und Kaufgeb\u00fchr je St\u00fcck.",
        "? not checked":
            "? nicht gepr\u00fcft",
        "EVE did not send the prices for this item, so Eve MoMa does not know if you are still on top. Press \u201eCheck orders\u201c again.":
            "EVE hat f\u00fcr dieses Item keine Preise geschickt. Eve MoMa wei\u00df deshalb nicht, ob du noch vorn liegst. Dr\u00fcck noch einmal auf \u201eOrders pr\u00fcfen\u201c.",
        "No prices for {n} order(s) \u2013 EVE did not answer. Press \u201eCheck orders\u201c again.":
            "Keine Preise f\u00fcr {n} Order(s) \u2013 EVE hat nicht geantwortet. Dr\u00fcck noch einmal auf \u201eOrders pr\u00fcfen\u201c.",
        "Supply at the destination: units on sell orders.":
            "Angebot im Ziel: St\u00fcck auf Sell-Orders.",
        "How far the order at the destination sits above what is ACTUALLY paid there (\u00d8 of the 30-day history). +10 % is a normal regional difference; +5000 % is a fantasy sell order nobody ever buys. \u201e\u2013\u201c = no history, or the destination price is itself an estimate.":
            "Wie weit die Order am Ziel über dem liegt, was dort TATSÄCHLICH bezahlt wird (\u00d8 der 30-Tage-Historie). +10 % ist ein normaler Regionsunterschied; +5000 % ist eine Fantasie-Verkaufsorder, die nie jemand kauft. \u201e\u2013\u201c = keine Historie, oder der Zielpreis ist selbst eine Schätzung.",
        "Rating: the margin, held against the sales volume at the destination. A caveat (destination price unrealistic or estimated, destination hardly traded, volume unknown) beats a good margin.":
            "Bewertung: die Marge, gemessen am Handelsvolumen im Ziel. Ein Vorbehalt (Zielpreis unrealistisch oder gesch\u00e4tzt, Ziel kaum gehandelt, Volumen unbekannt) schl\u00e4gt eine gute Marge.",
        "No destination history for the comparison, or the destination price is itself an estimate from that history - then the comparison would only confirm itself.":
            "Keine Ziel-Historie f\u00fcr den Vergleich, oder der Zielpreis ist selbst eine Sch\u00e4tzung aus dieser Historie - dann w\u00fcrde der Vergleich nur sich selbst best\u00e4tigen.",
        "The sell order at the destination is far above everything actually paid there - most likely a fantasy order nobody buys from. The margin next to it is then worthless.":
            "Die Verkaufsorder im Ziel liegt weit \u00fcber allem, was dort tats\u00e4chlich bezahlt wird - h\u00f6chstwahrscheinlich eine Fantasie-Order, bei der niemand kauft. Die Marge daneben ist dann wertlos.",
        "price unrealistic":
            "Zielpreis unrealistisch",
        "vs \u00d8 destination":
            "vs \u00d8 Ziel",
        "\u00d8 daily volume at the destination (market history): how many units actually trade there per day. \u201e\u2014\u201c = no history (e.g. structure).":
            "\u00d8 Tagesvolumen im Ziel (Markthistorie): wie viele St\u00fcck dort pro Tag tats\u00e4chlich gehandelt werden. \u201e\u2014\u201c = keine Historie (z. B. Struktur).",
        "Best all-round flips: provably BOTH sides served daily, real depth at the best price, short cycles. Competition is not filtered hard - weak deals slide down the ranking.":
            "Beste Allround-Flips: beweisbar t\xe4glich BEIDE Seiten bedient, echte Tiefe am Bestpreis, kurze Zyklen. Konkurrenz wird nicht hart gefiltert - schwache Deals rutschen im Ranking nach unten.",
        "Modules/ammo/small ships: solid profit per unit, traded on both sides daily.":
            "Module/Munition/kleine Schiffe: solider St\xfcckgewinn, t\xe4glich beidseitig gehandelt.",
        "Ships & expensive items: few units are enough, but fat profit per flip. Two-sidedness requirement deliberately milder.":
            "Schiffe & Teures: wenig St\xfcck reicht, daf\xfcr dicker Gewinn je Flip. Beidseitigkeits-Anspruch bewusst milder.",
        "Quick turnover without penny goods: modules/rigs with daily two-sided trading.":
            "Schneller Umschlag ohne Cent-Ware: Module/Rigs mit t\xe4glich beidseitigem Handel.",
        "Max. 8 rivals: your order stays in front for a long time without constant 0.01-ISKing. In return, milder two-sidedness requirement.":
            "Max. 8 Rivalen: deine Order bleibt lange vorn, ohne st\xe4ndiges 0.01-isken. Daf\xfcr milder Beidseitigkeits-Anspruch.",
        "Patience goods: 1 fill can save the week (\u22651M per unit). Long days of stock are fine here.":
            "Geduldsware: 1 Fill kann die Woche retten (\u22651M je St\xfcck). Lange Bestandstage sind hier ok.",
        "Mid volume off the mass hit lists: enough trading for fills, too inconspicuous for the 0.01-ISKers.":
            "Mittelvolumen abseits der Massen-Hitlisten: gen\xfcgend Handel f\xfcr Fills, zu unauff\xe4llig f\xfcr die 0.01-Isker.",
        "Ranks by profit per tied-up ISK: short cycles and two-sided trading so your capital never sits idle.":
            "Rankt nach Gewinn pro gebundenem ISK: kurze Zyklen und beidseitiger Handel, damit dein Kapital nie herumliegt.",
        "From 50M per unit: few trades, \u22652M profit per flip.":
            "Ab 50M je St\xfcck: wenige Trades, \u22652M Gewinn pro Flip.",
        "Liquid items with a small dip (\u22656 %) and quickly MEASURED recovery. A dip below your fees never pays - the diagnostic line counts such items under \u201eno profit after fees\u201c.":
            "Liquide Items mit kleinem Dip (\u22656 %) und schnell GEMESSENER Erholung. Ein Dip unterhalb deiner Geb\xfchren lohnt nie - solche Items z\xe4hlt die Diagnosezeile unter \u201ekein Gewinn nach Geb\xfchren\u201c.",
        "\u226520 % below the yearly baseline: larger cushion, longer holding time. Watch the \u26a0 dump flag - crashes with mass volume are NOT dips.":
            "\u226520 % unter der Jahres-Basislinie: gr\xf6\xdferes Polster, l\xe4ngere Haltezeit. Auf das \u26a0-Dump-Flag achten - St\xfcrze mit Massen-Volumen sind KEINE Dips.",
        "Small discount on very liquid goods: many units, short cycle, small margin x mass.":
            "Kleiner Rabatt auf sehr liquide Ware: viele St\xfcck, kurzer Zyklus, kleine Marge x Masse.",
        "Priority on resale: \u226510 realistically sellable units/day (volume divided by sell competition) - you never sit on the stock for long.":
            "Priorit\xe4t auf dem Wiederverkauf: \u226510 realistisch verkaufbare St\xfcck/Tag (Volumen geteilt durch Sell-Konkurrenz) - du sitzt nie lange auf dem Bestand.",
        "The middle way: decent discount (\u226510 %), solid expectation (\u22658 % after fees), moderate volume. For all hits between \u201esmall dip\u201c and \u201edeep cushion\u201c.":
            "Der Mittelweg: ordentlicher Rabatt (\u226510 %), solide Erwartung (\u22658 % nach Geb\xfchren), moderates Volumen. F\xfcr alle Treffer zwischen \u201ekleiner Dip\u201c und \u201etiefes Polster\u201c.",
        "From 5M per unit, \u2265150k expected profit per unit - few positions, patience needed.":
            "Ab 5M je St\xfcck, \u2265150k erwarteter Gewinn pro Einheit - wenige Positionen, Geduld n\xf6tig.",
        "Open corp window in game":
            "Corp-Fenster ingame \u00f6ffnen",
        "\u00d8 purchase":
            "\u00d8-Kauf",
        "Already listed in the market \u2013 your sell order is running, you are waiting for a buyer. Nothing more to do.":
            "Bereits im Markt gelistet \u2013 deine Verkaufs-Order l\u00e4uft, du wartest auf einen K\u00e4ufer. Nichts weiter zu tun.",
        "The market scan is already running in the background ({s} s) \u2013 the prices come in by themselves.":
            "Der Markt-Scan l\u00e4uft schon im Hintergrund ({s} s) \u2013 die Preise kommen von selbst.",
        "{hub} was just scanned ({age}s ago) \u2013 using the fresh data ({n} items). Rescan possible in {secs}s.":
            "{hub} wurde gerade gescannt (vor {age}s) \u2013 nutze die frischen Daten ({n} Items). Neu-Scan in {secs}s m\u00f6glich.",
        "Double-click = price history. T1/T2/T3 only \u2013 LP/faction excluded. Build cost is an estimate (without your system/rigs, without LP cost).":
            "Doppelklick = Kursverlauf. Nur T1/T2/T3 \u2013 LP/Faction ausgeschlossen. Baukosten sind eine Sch\u00e4tzung (ohne dein System/Rigs, ohne LP-Kosten).",
        "Already on hand \u2013 what do you have where?":
            "Schon vorhanden \u2013 was hast du wo?",
        "Item / character":
            "Item / Charakter",
        "at build location":
            "am Bau-Ort",
        "Only relevant if you tick this row on purpose - the plan builds this item, so nothing goes to the shopping list for it.":
            "Nur wichtig, wenn du diese Zeile absichtlich ankreuzt \u2013 der Plan baut dieses Item selbst, es wandert also nichts daf\u00fcr in die Einkaufsliste.",
        "The FULL demand of the plan \u2013 not what is left to buy. The difference to \u201eMissing\u201c is what the plan already covers from stock, from what it builds itself and from reprocessing. Subtracting \u201eOwned\u201c from this does NOT give \u201eMissing\u201c.":
            "Der VOLLE Bedarf des Plans \u2013 nicht das, was noch zu kaufen ist. Die Differenz zu \u201eFehlt\u201c ist das, was der Plan schon aus Bestand, Selbstgebautem und Wiederaufbereitung deckt. \u201eBesitze\u201c davon abzuziehen ergibt NICHT \u201eFehlt\u201c.",
        "Full demand {need}. The plan already covers {cov} (stock, self-built, reprocessing) \u2013 {miss} left to buy.":
            "Voller Bedarf {need}. Der Plan deckt davon bereits {cov} (Bestand, Selbstgebautes, Wiederaufbereitung) \u2013 {miss} bleiben zu kaufen.",
        # emm685 - der Knopf "Neu verteilen" im Runplaner.
        # emm689 - die Spalten der Nachlauf-Zeile.
        "add {n} runs \u00b7 {j} blueprint(s)":
            "{n} Runs nachlegen \u00b7 {j} Blaupause(n)",
        # emm693 - Besitz-Spalte: freie Blaupausen + die im Job.
        "{n} + {m} in job":
            "{n} + {m} im Job",
        # emm696 - 16 nachgezogene Uebersetzungen (aa257) + Meta-Dropdown.
        ' {n2} item(s) also capped by order-book depth (avg. price would otherwise rise too far above best price).':
            ' {n2} Posten zusätzlich durch die Orderbuch-Tiefe gedeckelt (der Durchschnittspreis stiege sonst zu weit über den Bestpreis).',
        ' ❗ This item alone costs {cost} – at least 10 % of your {budget} target budget. It has no quantity suggestion to scale down automatically; adjust or remove it by hand if the total must fit the budget.':
            ' ❗ Dieser Posten allein kostet {cost} – mindestens 10 % deines Zielbudgets von {budget}. Er hat keinen Mengenvorschlag zum automatischen Herunterskalieren; passe ihn von Hand an oder entferne ihn, wenn die Summe ins Budget passen muss.',
        '(scanned hub only)':
            '(nur gescannter Hub)',
        '+ optional:':
            '+ optional:',
        "Additional hub A for purchasing materials for THIS plan. Empty = buy everything at the scanned hub, as before. Set it to split the shopping list between two hubs - for each material, the cheaper of the chosen hubs (including that hub's own freight cost) is used.":
            'Zusätzlicher Hub A für den Materialeinkauf DIESES Plans. Leer = alles wie bisher am gescannten Hub kaufen. Setze ihn, um die Einkaufsliste auf zwei Hubs zu verteilen - je Material zählt der günstigere der gewählten Hubs (inklusive dessen eigener Frachtkosten).',
        'Buy from:':
            'Kaufen bei:',
        'Filter by item category (Ships/Modules/Rigs/Drones/… – all checked = no filter). Needs „Load SDE“ once.':
            'Nach Item-Kategorie filtern (Schiffe/Module/Rigs/Drohnen/… – alles angehakt = kein Filter). Braucht einmal „SDE laden“.',
        'Filter by meta class (Tech I/II/III, Faction, Officer, Deadspace, Storyline, …) – all checked = no filter.':
            'Nach Meta-Klasse filtern (Tech I/II/III, Faction, Officer, Deadspace, Storyline, …) – alles angehakt = kein Filter.',
        'How far the current sell price is above the REAL 365-day low (the daily low, not the window average) - 0 % = right at the yearly low. Green ≤ 15 %, amber ≤ 50 %, red above that. Display is capped at „+500 %+“ (a single distorted history low can otherwise blow the raw number up absurdly) - sorting still uses the real value. Already nudges the ranking a little (all presets), independent of „below normal %“. Items stuck WITHIN 15 % of this low for 2+ months straight are filtered out entirely (falling knife, not a fresh dip) - see the funnel line above if the list looks short. „–“ = not enough 1-year history yet.':
            'Wie weit der aktuelle Verkaufspreis über dem ECHTEN 365-Tage-Tief liegt (Tages-Tief, nicht Fenster-Mittel) - 0 % = genau am Jahrestief. Grün ≤ 15 %, Amber ≤ 50 %, darüber rot. Anzeige bei „+500 %+“ gedeckelt (ein einzelner verrutschter Tiefstwert bläht die rohe Zahl sonst absurd auf) - sortiert wird nach dem echten Wert. Schiebt die Rangfolge schon leicht an (alle Presets), unabhängig von „unter Normal %“. Items, die seit 2+ Monaten DAUERHAFT binnen 15 % dieses Tiefs kleben, fliegen ganz raus (fallendes Messer, kein frischer Rücksetzer) - siehe Trichterzeile oben, wenn die Liste kurz wirkt. „–“ = noch nicht genug 1-Jahres-Historie.',
        'No build structures linked yet - set them under Settings → Structures first.':
            'Noch keine Baustrukturen verknüpft - lege sie zuerst unter Einstellungen → Strukturen fest.',
        'No locations loaded yet - open Stock locations first.':
            'Noch keine Orte geladen - öffne zuerst Stock Locations.',
        'Only build structures (like plan)':
            'Nur Baustrukturen (wie der Plan)',
        "Second additional hub B, only counts while "
        "\u201eActivate Multi-Hub\u201c is on.":
            "Zweiter zusaetzlicher Hub B, zaehlt nur solange "
            "\u201eMulti-Hub aktivieren\u201c an ist.",
        "Switches on exactly the structures linked under Settings → Structures (the same set the build plan's shopping list uses when its stock scope is not „everywhere“) - every other location goes off, so both pages agree.":
            'Schaltet genau die unter Einstellungen → Strukturen verknüpften Strukturen ein (dieselbe Menge, die die Einkaufsliste des Bauplans nutzt, wenn sein Bestandsumfang nicht „überall“ ist) - jeder andere Ort geht aus, damit beide Seiten übereinstimmen.',
        'vs 1Y low':
            'vs 1J-Tief',
        '{n} build structure(s) switched on, everything else off – same set the build plan uses.':
            '{n} Baustruktur(en) eingeschaltet, alles andere aus – dieselbe Menge, die der Bauplan nutzt.',
        'Other (Abyssal/Premium/Limited …)':
            'Sonstige (Abyssal/Premium/Limited …)',
        # emm698 - Sperre gegen verfruehten Charakter-Haken (Nutzer 25.10.2026).
        # emm697 - Tooltip auf dem Charakter-Punkt (Nutzer 25.10.2026).
        "Nothing to do for {name} in this stage – all {n} position(s) are covered: {done} delivered or ticked, {run} still in the build queue. The checkbox above moves them all together.":
            "Nichts zu tun für {name} in dieser Stufe – alle {n} Position(en) sind gedeckt: {done} geliefert oder abgehakt, {run} noch in der Bauschleife. Der Haken oben zieht alle zusammen mit.",
        "Redistribute":
            "Neu verteilen",
        "Nothing changed: this plan is built in parallel. Open „Build in parallel“ and press „Redistribute the rest“.":
            "Nichts geändert: Dieser Plan wird parallel gebaut. Öffne „Gleichzeitig bauen“ und drück dort „Rest neu verteilen“.",
        "Runs redistributed \u2713":
            "Runs neu verteilt \u2713",
        "Press this after you have bought or used up blueprints - the planner then reads your blueprints again and splits the runs anew, so the longest reaction gets all copies and the stage finishes at one time.\n\nYour ticks and the runs already delivered stay untouched. Finished runs collapse together and fully covered rows disappear, so the leftovers end up on as few rows as possible - nothing you have already built is offered to you again.\n\nWithout this the split stays exactly as it is - that is the point of a frozen plan.":
            "Dr\u00fcck das, nachdem du Blaupausen gekauft oder verbraucht hast \u2013 der Planer liest deine Blaupausen dann neu ein und teilt die Runs neu auf, so dass die l\u00e4ngste Reaktion alle Kopien bekommt und die Stufe m\u00f6glichst gleichzeitig fertig wird.\n\nDeine Haken und die bereits gelieferten Runs bleiben unangetastet. Fertige Runs fallen zusammen und voll gedeckte Zeilen verschwinden, die Reste landen also auf m\u00f6glichst wenigen Zeilen \u2013 nichts, was du schon gebaut hast, wird dir noch einmal angeboten.\n\nOhne das bleibt die Aufteilung genau so, wie sie ist \u2013 daf\u00fcr ist ein eingefrorener Plan ja da.",
        "Nothing to do - your tick counts. ":
            "Nichts zu tun \u2013 dein Haken gilt. ",
        "ESI confirms {n} runs.":
            "ESI best\u00e4tigt {n} Runs.",
        "ESI has not seen a delivered job yet; that is normal for up to an hour.":
            "ESI hat noch keinen abgelieferten Job gesehen; bis zu einer Stunde ist das normal.",
        # emm681 - warum die Zeiten im eingefrorenen Plan stehenbleiben.
        "Nothing to do - these times stay put now.\n\nThe frozen plan keeps the blueprint count it had when you froze it, so the same runs stay with the same characters while you build. Before, every used-up blueprint copy quietly changed the split.\n\nWant it recalculated with your blueprints as they are today? Press \u201eRedistribute\u201c here in the Run planner. Do NOT unfreeze for this - that would also drop the frozen stock the „delivered since“ count is based on.":
            "Nichts zu tun – diese Zeiten bleiben jetzt stehen.\n\nDer eingefrorene Plan behält den Blaupausen-Stand von damals, dieselben Runs bleiben also während des Bauens bei denselben Charakteren. Vorher hat jede verbrauchte Blaupausen-Kopie die Aufteilung still verändert.\n\nDu willst neu rechnen lassen, mit deinen Blaupausen von heute? Dann hier im Run planner \u201eNeu verteilen\u201c drücken. NICHT dafür auftauen – das wirft auch den Einfrier-Bestand weg, auf dem „geliefert seit“ beruht.",
        "Do not start this again before you have checked it: ESI already shows it running at {who} ({what}).":
            "Starte das nicht nochmal, ohne vorher nachzusehen: ESI zeigt es bereits laufend bei {who} ({what}).",
        "Assign this job to a plan (button \u201eJob assignments\u201c), otherwise it counts for none: a job for this item is running, but \u201e{plan}\u201c claims it too, and ESI does not say which plan a job belongs to.":
            'Ordne diesen Job einem Plan zu (Knopf „Job-Zuordnungen“), sonst zählt er für keinen: ein Job dieses Items läuft, aber „{plan}“ beansprucht ihn ebenfalls, und ESI sagt nicht, zu welchem Plan ein Job gehört.',
        "Check in game whether all these runs really started: you ticked {n}, ESI sees only {m}. The missing {d} run(s) count as open again, so their material is back in the shopping list. Your tick stays visible \u2013 if ESI confirms them later, it counts in full again by itself.":
            "Sieh im Spiel nach, ob wirklich alle diese Runs gestartet sind: du hast {n} abgehakt, ESI sieht nur {m}. Die fehlenden {d} Run(s) z\u00e4hlen wieder als offen, ihr Material steht also wieder auf der Einkaufsliste. Dein Haken bleibt sichtbar \u2013 best\u00e4tigt ESI sie sp\u00e4ter doch, z\u00e4hlt er von selbst wieder voll.",
        "{n} run(s) still open":
            "{n} Run(s) noch offen",
        "Start {n} more run(s) of this item. All planned runs are done, but the next stage has used up the output and needs more. The frozen plan itself stays unchanged - this is only what you still have to do.":
            "Fahre {n} weitere(n) Run(s) dieses Items. Alle geplanten Runs sind erledigt, aber die n\u00e4chste Stufe hat den Ausstoss verbraucht und braucht mehr. Der eingefrorene Plan bleibt unver\u00e4ndert \u2013 das hier ist nur, was du noch tun musst.",
        "Wait for {w} or make more of it first - this row needs {n} and only {d} are in the hangar. Running jobs do not count here: their output is not in the hangar yet.":
            "Warte auf {w} oder baue erst mehr davon \u2013 diese Zeile braucht {n}, im Hangar liegen nur {d}. Laufende Jobs z\u00e4hlen hier nicht: ihr Ausstoss liegt noch nicht im Hangar.",
        "Assign this job (button \u201e\u2026 not assigned \u2013 assign\u201c) - until you do, it counts for no plan at all. More than one plan builds this item, so ESI cannot decide it.":
            "Ordne diesen Job zu (Knopf \u201e\u2026 nicht zugeordnet \u2013 zuordnen\u201c) \u2013 bis dahin z\u00e4hlt er f\u00fcr gar keinen Plan. Mehr als ein Plan baut dieses Item, ESI kann es also nicht entscheiden.",
        "Nothing to do - you can skip this ore. Every mineral it was planned for is already in stock for this plan (reprocessed or bought), so it is not on the shopping list either.":
            "Nichts zu tun \u2013 dieses Erz kannst du \u00fcberspringen. Jedes Mineral, f\u00fcr das es eingeplant war, liegt f\u00fcr diesen Plan schon bereit (verarbeitet oder gekauft); es steht deshalb auch nicht auf der Einkaufsliste.",
        "To buy":
            "Zu kaufen",
        "To buy (+{p} %)":
            "Zu kaufen (+{p} %)",
        "Buffer":
            "Puffer",
        "What the buffer adds on top \u2013 \u201eTo buy\u201c already contains it. 0 % means no extra.":
            "Was der Puffer obendrauf legt \u2013 \u201eZu kaufen\u201c enth\u00e4lt ihn schon. 0 % hei\u00dft kein Aufschlag.",
        "{m} missing + {p} % buffer = {k} bought":
            "{m} fehlen + {p} % Puffer = {k} gekauft",
        "m³":
            "m³",
        "Packaged volume of the quantity in \u201eTo buy\u201c \u2013 the same value the build plan charges freight on.":
            "Gepacktes Volumen der Menge in \u201eZu kaufen\u201c \u2013 genau das Volumen, auf das der Bauplan Fracht rechnet.",
        "{v} m³ per unit × {k} = {g} m³":
            "{v} m³ je Stück × {k} = {g} m³",
        "No packaged volume known – counts as 0 m³ "
        "for the freight.":
            "Kein gepacktes Volumen bekannt – zählt für die "
            "Fracht als 0 m³.",
        "Volume of this list: {v} m³":
            "Volumen dieser Liste: {v} m³",
        "× {r} ISK/m³ = {k} ISK freight":
            "× {r} ISK/m³ = {k} ISK Fracht",
        "⚠ {n} position(s) without a known volume – "
        "they count as 0 m³":
            "⚠ {n} Position(en) ohne bekanntes Volumen – "
            "sie zählen als 0 m³",
        "What you own IN TOTAL \u2013 per portfolio, at ANY location.":
            "Was du INSGESAMT besitzt \u2013 laut Portfolio, an JEDEM Ort.",
        "{n} histories loaded":
            "{n} Verl\u00e4ufe geladen",
        "{n} items without trading":
            "{n} Items ohne Handel",
        "throttled by CCP \u2013 continue later":
            "von CCP gedrosselt \u2013 sp\u00e4ter fortsetzen",
        "  (Build margin & profit = produce and sell; build cost is an estimate without your system/rigs.)":
            "  (Bau-Marge & Profit = produzieren und verkaufen; Baukosten sind eine Sch\u00e4tzung ohne dein System/Rigs.)",
        "  (here you buy to hold \u2013 profit only on recovery.)":
            "  (hier kaufst du zum Halten \u2013 Gewinn erst bei Erholung.)",
        'Build plan not fully calculated yet – wait a moment, or close it and open it again.':
            'Bauplan ist noch nicht fertig berechnet – kurz warten oder schließen und neu öffnen.',
        "No characters/client ID linked.":
            "Keine Charaktere/Client-ID verkn\u00fcpft.",
        "{n} error(s) (missing scope? re-link)":
            "{n} Fehler (fehlender Scope? Neu verkn\u00fcpfen)",
        "Implants \u2026":
            "Implantate \u2026",
        " (+{s}% surplus)":
            " (+{s}% \u00dcberschuss)",
        " + {n} invention items":
            " + {n} Invention-Posten",
        " ({n} already in the hangar, not bought)":
            " ({n} schon im Hangar, nicht gekauft)",
        "Decryptors":
            "Decryptoren",
        "  \u26a0 {what} NOT bought along - tick at \u201eInclude inventions\u201c missing":
            "  \u26a0 {what} NICHT mitgekauft - H\u00e4kchen bei \u201eInventions miteinbeziehen\u201c fehlt",
        "{n} materials{inv} \u2192 shopping list{extra} \u2713{warn}":
            "{n} Materialien{inv} \u2192 Einkaufsliste{extra} \u2713{warn}",
        "Progress: being checked \u2026":
            "Fortschritt: wird gepr\u00fcft \u2026",
        "Load SDE needed":
            "SDE laden n\u00f6tig",
        "403 no access":
            "403 kein Zugriff",
        "404 unknown":
            "404 unbekannt",
        "skipped (error limit)":
            "\u00fcbersprungen (Error-Limit)",
        "\u26a0 No sell order for this item at the chosen sales hub \u2013 the price stays from the scanned hub.":
            "\u26a0 Am gew\u00e4hlten Verkaufs-Hub gibt es keine Sell-Order f\u00fcr dieses Item \u2013 der Preis bleibt vom gescannten Hub.",
        "\u26a0 Sale price at the chosen hub not loadable: ":
            "\u26a0 Verkaufspreis am gew\u00e4hlten Hub nicht ladbar: ",
        "linked to {where}{auto} \u2013 material lying there counts towards this plan":
            "verkn\u00fcpft mit {where}{auto} \u2013 Material, das dort liegt, z\u00e4hlt f\u00fcr diesen Plan",
        "Nothing here right now \u2013 ESI found neither assets nor orders. As soon as you have material here it is detected and counted automatically. Rigs, tax and system index of this structure count regardless, already.":
            "Hier liegt aktuell nichts \u2013 ESI hat weder Assets noch Orders gefunden. Sobald du hier Material hast, wird es automatisch erkannt und gez\u00e4hlt. Rigs, Steuer und System-Index dieser Struktur z\u00e4hlen unabh\u00e4ngig davon l\u00e4ngst.",
        "Not searched yet \u2013 click \u201eFind locations and link all\u201c on the right once, then the stock from here counts in the build plan. Rigs, tax and system index count even WITHOUT a link \u2013 only the hangar stock needs it.":
            "Noch nicht gesucht \u2013 einmal \u201eOrte finden und alle verkn\u00fcpfen\u201c rechts klicken, dann z\u00e4hlen die Best\u00e4nde von hier im Bauplan. Rigs, Steuer und System-Index z\u00e4hlen auch OHNE Verkn\u00fcpfung \u2013 nur der Lagerbestand braucht sie.",
        "Edit structure":
            "Struktur bearbeiten",
        "{n} buildable hits ({hub}).":
            "{n} baubare Treffer ({hub}).",
        "\u26a0 {n} candidates WITHOUT price history skipped":
            "\u26a0 {n} Kandidaten OHNE Preishistorie \u00fcbersprungen",
        " (ESI limit reached)":
            " (ESI-Limit erreicht)",
        " \u2013 the history is loaded in the background, press \u201eCalculate\u201c again in a few minutes. Tip: minimum volume 0 shows them right away (without the sales check).":
            " \u2013 die Historie wird im Hintergrund nachgeladen, in ein paar Minuten erneut \u201eBerechnen\u201c dr\u00fccken. Tipp: Mindest-Volumen 0 zeigt sie sofort (ohne Absatz-Pr\u00fcfung).",
        "not buildable":
            "nicht baubar",
        "below margin (quick estimate)":
            "unter Marge (Schnellsch\u00e4tzung)",
        "below margin (exact calculation)":
            "unter Marge (genaue Rechnung)",
        "above the display limit (not discarded)":
            "\u00fcber dem Anzeige-Limit (nicht verworfen)",
        "\u26a0 analysis error":
            "\u26a0 Analyse-Fehler",
        "Filtered: ":
            "Gefiltert: ",
        "{n} analysed (sample of {sf} buildable candidates at the hub).":
            "{n} analysiert (Stichprobe aus {sf} baubaren Kandidaten am Hub).",
        "{n} analysed (all buildable candidates at the hub \u2013 the market scan found no more here).":
            "{n} analysiert (alle baubaren Kandidaten am Hub \u2013 mehr hat der Markt-Scan hier nicht gefunden).",
        "\u26a0 {n} candidates not assigned \u2013 a gate is missing in the funnel.":
            "\u26a0 {n} Kandidaten nicht zugeordnet \u2013 im Trichter fehlt ein Tor.",
        "{n} T2/T3 items skipped: BPC not inventable, only available via LP store/drop \u2013 the BPC price is missing from the calculation and would distort the margin.":
            "{n} T2/T3-Items \u00fcbersprungen: BPC nicht erfindbar, nur \u00fcber LP-Store/Drop zu bekommen \u2013 der BPC-Preis fehlt in der Rechnung und w\u00fcrde die Marge verf\u00e4lschen.",
        "\u26a0 {n} hits marked with \u2265 {pct} % adjusted-price share (material without a sell order at the hub) \u2013 build cost uncertain there.":
            "\u26a0 {n} Treffer mit \u2265 {pct} % Adjusted-Price-Anteil markiert (Material ohne Sell-Order am Hub) \u2013 Baukosten dort unsicher.",
        "{pct} % of the build cost comes from the adjusted-price fallback: there is currently no sell order for this material at the hub. The adjusted price is an ESI average, not an offer - the build cost can be off in either direction.":
            "{pct} % der Baukosten stammen aus dem Adjusted-Price-R\u00fcckfall: f\u00fcr dieses Material gibt es am Hub gerade keine Sell-Order. Der Adjusted Price ist ein ESI-Mittelwert, kein Angebot - die Baukosten k\u00f6nnen in beide Richtungen daneben liegen.",
        "Invention is calculated as 0 because own BPCs/BPOs are on hand - without them it would be {isk}/unit more. The saving only holds as long as the copies last.":
            "Invention ist mit 0 gerechnet, weil eigene BPCs/BPOs vorliegen - ohne sie w\u00e4ren es {isk}/Stk mehr. Die Ersparnis gilt nur, solange die Kopien reichen.",
        "Build cost: ":
            "Baukosten: ",
        "Build cost: unknown":
            "Baukosten: unbekannt",
        "Sell now (sell): ":
            "Verkauf jetzt (Sell): ",
        "Profit/day: ":
            "Gewinn/Tag: ",
        "ISK/h: {isk} (profit/unit \u00f7 build time/unit, incl. self-built intermediates)":
            "ISK/Std: {isk} (Gewinn/Stk \u00f7 Bauzeit/Stk, inkl. selbst gebauter Zwischenprodukte)",
        "Profit/m\u00b3: {isk} \u00b7 volume {vol} m\u00b3/unit":
            "Gewinn/m\u00b3: {isk} \u00b7 Volumen {vol} m\u00b3/Stk",
        "\u00d8 daily volume: ":
            "\u00d8 Tagesvolumen: ",
        "unknown (history still loading)":
            "unbekannt (Historie l\u00e4dt noch)",
        "units":
            "Stk",
        "Volatility: ":
            "Volatilit\u00e4t: ",
        "Days of stock: ":
            "Bestandstage: ",
        "Recalculated exactly with a realistic batch size of {n} units.":
            "Genau nachgerechnet mit einer realistischen Losgr\u00f6\u00dfe von {n} St\u00fcck.",
        "Minimum profit per m\u00b3 of cargo hold. Decisive in regional trading: shows what pays off per transport volume. 0 = off.":
            "Mindest-Gewinn pro m\u00b3 Frachtraum. Beim Regional-Trading entscheidend: zeigt, was sich pro Transportvolumen lohnt. 0 = aus.",
        "\uff0b Other structure (paste in-game link) \u2026":
            "\uff0b Andere Struktur (Ingame-Link einf\u00fcgen) \u2026",
        # emm893: das Feld ist jetzt beschreibbar, der Text sagt das auch
        # (Nutzer 10.11.2026: "ich kann nichmal mit der Maus ins
        # Eingabefeld klicken, da gibts nur ein dropdown mehr nicht").
        "Choose a structure (found from your orders) \u2013 or paste an in-game link straight into this field (e.g. your Azbel). The link or ID of an NPC station works too - it is added as a market hub.\n\nHow to copy it: dock there in game, right-click the structure/station name and choose \u201eCopy Info\u201c:":
            "Struktur w\u00e4hlen (aus deinen Orders gefunden) \u2013 oder einen Ingame-Link direkt in dieses Feld einf\u00fcgen (z. B. deine Azbel). Der Link oder die ID einer NPC-Station geht auch - sie kommt als Markt-Hub dazu.\n\nSo kopierst du sie: ingame dort andocken, Rechtsklick auf den Struktur-/Stationsnamen und \u201eCopy Info\u201c w\u00e4hlen:",
        "Station removed from the hub list.":
            "Station aus der Hub-Liste entfernt.",
        "\n\u26a0 Current book spread is WIDER than what the item historically yields daily (throwaway-order suspicion) - the rating uses the realistic profit.":
            "\n\u26a0 Aktueller Buch-Spread ist BREITER als das, was das Item historisch t\u00e4glich hergibt (Wegwerf-Order-Verdacht) - Wertung nutzt den realistischen Gewinn.",
        "Searching your structures (assets + orders) \u2026 may take 10\u201320 s":
            "Suche deine Strukturen (Assets + Orders) \u2026 kann 10\u201320 s dauern",
        "Resolving names & volumes \u2026":
            "L\u00f6se Namen & Volumina auf \u2026",
        "{n} pairs checked":
            "{n} Paare gepr\u00fcft",
        "\u26a0 {n} without destination history (structure) \u2013 sales filter NOT applicable there, check demand yourself":
            "\u26a0 {n} ohne Ziel-Historie (Struktur) \u2013 Absatzfilter dort NICHT anwendbar, Nachfrage selbst pr\u00fcfen",
        " units via buy order at {bid} \u00b7 outlay {cost}":
            " St\u00fcck per Buy-Order \u00e0 {bid} \u00b7 Einsatz {cost}",
        " \u00b7 pays off up to bid {cut} (min {m}% profit)":
            " \u00b7 lohnt bis Gebot {cut} (min {m}% Gewinn)",
        " units \u00b7 cost {cost} \u00b7 \u00d8 {avg}":
            " St\u00fcck \u00b7 Kosten {cost} \u00b7 \u00d8 {avg}",
        " \u00b7 pays off up to {cut} (min {m}% profit)":
            " \u00b7 lohnt bis {cut} (min {m}% Gewinn)",
        " \u00b7 only {n} available":
            " \u00b7 nur {n} verf\u00fcgbar",
        "  \u2713 already on the shopping list":
            "  \u2713 bereits in der Einkaufsliste",
        "added to the shopping list \u2713":
            "zur Einkaufsliste hinzugef\u00fcgt \u2713",
        "Item hidden temporarily":
            "Item vor\u00fcbergehend ausgeblendet",
        "Copies every row that is not set to \u201eBuy order\u201c (name + quantity) as a multibuy for buying right away from sell orders.":
            "Kopiert jede Zeile, die nicht auf \u201eBuy-Order\u201c steht (Name + Menge), als Multibuy f\u00fcr den Sofortkauf aus Sell-Orders.",
        " {n} row(s) set to \u201eBuy order\u201c are deliberately NOT copied \u2013 they need their own buy order, otherwise you buy at the expensive sell price instead of placing a cheap buy order yourself.":
            " {n} Zeile(n) auf \u201eBuy-Order\u201c werden bewusst NICHT mitkopiert \u2013 die brauchen eine eigene Buy-Order, sonst kaufst du zum teuren Sell-Preis statt selbst eine g\u00fcnstige Buy-Order zu stellen.",
        "New margin":
            "Marge neu",
        "\u00d8 purchase price from your collected transactions \u2013 the same number as in the portfolio.":
            "\u00d8-Einkaufspreis aus deinen gesammelten Transaktionen \u2013 dieselbe Zahl wie im Portfolio.",
        "\u26a0 fees eat the profit":
            "\u26a0 Geb\u00fchren fressen Gewinn",
        "\u26a0 no profit":
            "\u26a0 kein Gewinn",
        "\u26a0 loss":
            "\u26a0 Verlust",
        "\u26a0 outbid":
            "\u26a0 \u00fcberboten",
        "\u26a0 undercut":
            "\u26a0 unterboten",
        "This order has already been adjusted {n}\u00d7 - estimated broker fees from that so far: \u2248{fee}. That alone already eats the expected profit over the remaining quantity.":
            "Diese Order wurde schon {n}\u00d7 nachgebessert - gesch\u00e4tzte Broker-Geb\u00fchren dadurch bisher: \u2248{fee}. Das allein frisst den erwarteten Gewinn \u00fcber die Restmenge schon auf.",
        "{name} added to the shopping list (quantity 1).":
            "{name} in die Einkaufsliste (Menge 1).",
        
        "Already in the shopping list.":
            "Schon in der Einkaufsliste.",
        "Corporation \u201e{corp}\u201c was not found at ESI.":
            "Corporation \u201e{corp}\u201c wurde bei ESI nicht gefunden.",
        "The prices here come from \u201e{src}\u201c. Eve MoMa does not know current prices of \u201e{hub}\u201c, the hub chosen at the top. Run a market scan there or open the Sell list, then it can say what is worth selling.":
            "Die Preise hier stammen von \u201e{src}\u201c. Von \u201e{hub}\u201c, dem oben gew\u00e4hlten Hub, kennt Eve MoMa keine aktuellen Preise. Dort einen Markt-Scan fahren oder die Verkaufsliste \u00f6ffnen, dann kann es sagen, was sich zu verkaufen lohnt.",
        "No current prices of this hub yet \u2013 load the prices to see what is ready to sell.":
            "Noch keine aktuellen Preise von diesem Hub \u2013 lade die Preise, dann siehst du, was verkaufsbereit ist.",
        "Decided with the price at \u201e{hub}\u201c: {price}.":
            "Entschieden mit dem Preis in \u201e{hub}\u201c: {price}.",
        "Net margin above your target margin \u2013 sellable.":
            "Netto-Marge \u00fcber deiner Ziel-Marge \u2013 verkaufbar.",
        " Note: price is still below the normal level ({normal}) \u2013 there might be more, your call.":
            " Hinweis: Preis liegt noch unter dem Normalniveau ({normal}) \u2013 da ginge evtl. mehr, deine Entscheidung.",
        "Net margin below your target margin":
            "Netto-Marge unter deiner Ziel-Marge",
        ", normal level {normal} not reached yet":
            ", Normalniveau {normal} noch nicht erreicht",
        " \u2013 wait.":
            " \u2013 warten.",
        "\u2022 EVE server version changed:\n    {old} \u2192 {new}":
            "\u2022 EVE-Server-Version ge\u00e4ndert:\n    {old} \u2192 {new}",
        "\u2022 Recipe data (SDE) is newer:\n    {sde}":
            "\u2022 Baurezepte-Daten (SDE) sind neuer:\n    {sde}",
        "Worth building":
            "Lohnt sich zu bauen",
        "Daily evidence from the price history (like the orange dots of the in-game price table):\n\u2022 Buy side (lows reach the buy order): {buy} %\n\u2022 Sell side (highs reach the sell order): {sell} %\n\u2022 BOTH sides on the same day: {both} %\n100/100/100 = every day low at the bottom + high at the top = perfect flip item. The tradability on the left is weighted with this.\n\n\u00d8 cycle (queue buy + sell): {cyc} days per flip.\nRealistic profit/unit (median daily spread of the history): {prof} ISK ({roi} %)":
            "Tages-Belege aus der Preishistorie (wie die orangen Punkte der Ingame-Preistabelle):\n\u2022 Buy-Seite (Lows erreichen die Buy-Order): {buy} %\n\u2022 Sell-Seite (Highs erreichen die Sell-Order): {sell} %\n\u2022 BEIDE Seiten am selben Tag: {both} %\n100/100/100 = jeden Tag Low unten + High oben = perfektes Flip-Item. Die Handelbarkeit links ist damit gewichtet.\n\n\u00d8 Zyklus (Warteschlange Buy + Sell): {cyc} Tage je Flip.\nRealistischer Gewinn/Stk (Median-Tagesspread der Historie): {prof} ISK ({roi} %)",
        "Being loaded automatically from ESI \u2026":
            "Wird gerade automatisch aus ESI geladen \u2026",
        "Plan was saved before the reservation feature \u2013 open it once and save again, then the consumption list is there.":
            "Plan wurde vor der Reservierungs-Funktion gespeichert \u2013 einmal \u00f6ffnen und neu speichern, dann steht die Verbrauchsliste.",
        "Plan comes from an older version \u2013 its reservation does not know the SELF-BUILT yet. Open it once and save again, then it also protects intermediates.":
            "Plan stammt aus einer \u00e4lteren Fassung \u2013 seine Reservierung kennt das SELBSTGEBAUTE noch nicht. Einmal \u00f6ffnen und neu speichern, dann sch\u00fctzt sie auch Zwischenprodukte.",
        "{n} build structure(s) automatically linked to the real EVE structure: ":
            "{n} Bau-Struktur(en) automatisch mit der echten EVE-Struktur verkn\u00fcpft: ",
        "enough \u2713 (via BPC)":
            "genug \u2713 (via BPC)",
        "too few \u2013 {n} more runs (BPC) needed":
            "zu wenig \u2013 noch {n} Runs (BPC) n\u00f6tig",
        # Blaupause in einem offenen Vertrag (emm777)
        '{n} in contract':
            '{n} in Vertrag',
        "{n} not visible":
            "{n} nicht sichtbar",
        "not visible now \u2013 probably in your corp hangar":
            "gerade nicht sichtbar \u2013 wohl in deinem Corp-Hangar",
        "This plan knows {n} of them as yours. EVE shows a corp hangar only to Directors, so MoMa cannot see them there. Nothing to buy if you put them there.":
            "Dieser Plan kennt {n} davon als deine. EVE zeigt einen Corp-Hangar nur Directors, dort kann MoMa sie nicht sehen. Nichts zu kaufen, wenn du sie dort hingelegt hast.",
        'in an open contract \u2013 yours, free again once it is accepted '
        'or cancelled':
            'in einem offenen Vertrag \u2013 gehört dir, wieder frei sobald '
            'er angenommen oder zurückgezogen wird',
        "completely missing \u2013 you need {n}":
            "fehlt komplett \u2013 brauchst {n}",
        # (emm1604) Original oder Kopien
        "completely missing \u2013 1 original or 1 copy":
            "fehlt komplett \u2013 1 Original oder 1 Kopie",
        "completely missing \u2013 1 original or {n} copies":
            "fehlt komplett \u2013 1 Original oder {n} Kopien",
        "completely missing \u2013 you need 1 copy":
            "fehlt komplett \u2013 brauchst 1 Kopie",
        "completely missing \u2013 you need {n} copies":
            "fehlt komplett \u2013 brauchst {n} Kopien",
        "You own neither an original nor a copy. The plan needs {runs} runs, one copy carries at most {max}: {n} full copies. Copies with fewer runs: you need more of them.":
            "Du besitzt weder Original noch Kopie. Der Plan braucht {runs} Runs, eine Kopie tr\u00e4gt h\u00f6chstens {max}: {n} volle Kopien. Haben Kopien weniger Runs, brauchst du mehr davon.",
        "One original is always enough, but not every blueprint is sold as an original.":
            "Ein Original reicht immer, aber nicht jede Blaupause gibt es als Original.",
        "at: {ort}":
            "liegt an: {ort}",
        "Copy the blueprint name \u2013 paste it into the contract search in game.":
            "Blaupausen-Namen kopieren \u2013 im Spiel in die Vertragssuche einf\u00fcgen.",
        "\u2013 (load contract prices)":
            "\u2013 (Contract-Preise laden)",
        "Build margin: ":
            "Bau-Marge: ",
        "Profit/unit: ":
            "Gewinn/Stk: ",
        "Profit/m\u00b3: ":
            "Gewinn/m\u00b3: ",
        "   Base time: without blueprint TE, structure and skill bonus, and without copying and invention.":
            "   Grundzeit: ohne TE der Blaupause, ohne Struktur- und Skill-Bonus, ohne Kopieren und Invention.",
        "Quick estimate: T1 with ME 10, materials not rounded up, invention as an average. The build plan is the exact figure \u2013 for T2 its cost is usually 5\u201311 % higher.":
            "Schnelle Schätzung: T1 mit ME 10, Material nicht aufgerundet, Invention als Durchschnitt. Genau ist der Bauplan \u2013 bei T2 liegen seine Kosten meist 5\u201311 % höher.",
        "ISK/h: ":
            "ISK/Std: ",
        "Active contracts: ":
            "Aktive Contracts: ",
        " ({n} of them derived from bundles: ship+accessory contracts, extras deducted at Jita price)":
            " (davon {n} aus Bundles abgeleitet: Schiff+Zubeh\u00f6r-Contracts, Beilagen zum Jita-Preis abgezogen)",
        "Price range: ":
            "Preisspanne: ",
        "(Reference = MEDIAN of the contracts; the mean would be distorted by outliers.)":
            "(Referenz = MEDIAN der Contracts; Mittelwert w\u00fcrde von Ausrei\u00dfern verzogen.)",
        "{a} of {b} cached (\u22647 d)":
            "{a} von {b} gecachten (\u22647 T)",
        "{n} from cache (\u22647 d, complete)":
            "{n} aus Cache (\u22647 T, vollst\u00e4ndig)",
        "{n} newly loaded":
            "{n} neu geladen",
        "Required: ":
            "Ben\u00f6tigt: ",
        "Owned:  ":
            "Besitze:  ",
        "Missing:    ":
            "Fehlt:    ",
        "BUY":
            "KAUF",
        "BUILD":
            "BAU",
        "  (building would have cost {isk})":
            "  (Bau h\u00e4tte {isk} gekostet)",
        "  (market {isk})":
            "  (Markt {isk})",
        "{n} \u2192 shopping list \u2713":
            "{n} \u2192 Einkaufsliste \u2713",
        "Newly detected and linked: ":
            "Neu erkannt und verkn\u00fcpft: ",
        " \u2013 stock from there counts from the next fetch on.":
            " \u2013 Best\u00e4nde von dort z\u00e4hlen ab dem n\u00e4chsten Abruf mit.",
        "Checking actual sales at the destination \u2026":
            "Pr\u00fcfe tats\u00e4chlichen Absatz im Ziel \u2026",
        "Searching empty destination markets with sales \u2026":
            "Suche leere Zielm\u00e4rkte mit Absatz \u2026",
        "Outbidding to {price} leaves no flip profit after broker (buy) + tax/broker (sell) - the market sell is only {sell}.":
            "H\u00f6herbieten auf {price} l\u00e4sst nach Broker (Kauf) + Steuer/Broker (Verkauf) keinen Flip-Gewinn mehr \u00fcbrig - der Markt-Sell liegt nur bei {sell}.",
        "Undercutting to {price} would be BELOW your purchase price (\u00d8 {cost}) after tax + broker - you would make a loss.":
            "Unterbieten auf {price} l\u00e4ge nach Steuer + Broker UNTER deinem Einkaufspreis (\u00d8 {cost}) - du machst dann Verlust.",
        "Cancelled - {name} was NOT copied (loss warning).":
            "Abgebrochen - {name} wurde NICHT kopiert (Verlust-Warnung).",
        "Quantity applied \u2713":
            "Menge \u00fcbernommen \u2713",
        "No non-daytrade items in the shopping list.":
            "Keine Nicht-Daytrade-Items in der Einkaufsliste.",
        "No items in the shopping list. Add items first (e.g. in the build plan with \u201eGo to Shopping List\u201c).":
            'Keine Items in der Einkaufsliste. Erst Items hinzufügen (z. B. im Bauplan mit „Zur Einkaufsliste“).',
        "{n} daytrade item(s) NOT copied along \u2013 they need their own buy order, not Multibuy":
            "{n} Daytrade-Item(s) NICHT mitkopiert \u2013 die brauchen eine eigene Buy-Order, kein Multibuy",
        "Multibuy copied \u2713 ({n})":
            "Multibuy kopiert \u2713 ({n})",
        "{n} reaction formulas checked.":
            "{n} Reaktions-Formeln gepr\u00fcft.",
        "YIELD CENSUS (yield per run: number of formulas):":
            "AUSBEUTE-ZENSUS (Ausbeute je Run: Anzahl Formeln):",
        "!! {n} formula(s) with yield NULL/0 - the import silently turns that into 1!":
            "!! {n} Formel(n) mit Ausbeute NULL/0 - der Import macht daraus stillschweigend 1!",
        "!! {n} yield(s) do NOT arrive 1:1 in the loaded recipes!":
            "!! {n} Ausbeute(n) kommen NICHT 1:1 in den geladenen Rezepten an!",
        "Census: no anomalies, import arrived 1:1. \u2713":
            "Zensus: keine Anomalien, Import 1:1 angekommen. \u2713",
        "PATCH COMPARISON NOT POSSIBLE ({err}) \u2013 the census above still applies. Check again later with internet.":
            "PATCH-ABGLEICH NICHT M\u00d6GLICH ({err}) \u2013 der Zensus oben gilt trotzdem. Sp\u00e4ter mit Internet erneut pr\u00fcfen.",
        "!! {n} YIELD(S) OUTDATED (CCP patch) - first:":
            "!! {n} AUSBEUTE(N) VERALTET (CCP-Patch) - erste:",
        "   Product {pid}: local {loc}/run, game {game}/run":
            "   Produkt {pid}: lokal {loc}/Run, Spiel {game}/Run",
        "!! {n} INGREDIENT QUANTITY/QUANTITIES OUTDATED.":
            "!! {n} ZUTATENMENGE(N) VERALTET.",
        "\u26a0 {n} recipe(s) removed in game, still here locally.":
            "\u26a0 {n} Rezept(e) im Spiel entfernt, lokal noch da.",
        "\u26a0 {n} new recipe(s) in game, unknown locally.":
            "\u26a0 {n} neue(s) Rezept(e) im Spiel, lokal unbekannt.",
        "Patch comparison: ALL yields and ingredient quantities up to date. \u2713":
            "Patch-Abgleich: ALLE Ausbeuten und Zutatenmengen auf aktuellem Stand. \u2713",
        "-> run \u201eLoad SDE\u201c, then check again (must be empty afterwards).":
            "-> \u201eSDE laden\u201c ausf\u00fchren, dann erneut pr\u00fcfen (muss danach leer sein).",
        "Sales mode":
            "Verkaufs-Modus",
        "Inventory import (assets)":
            "Inventar-Import (Assets)",
        "Structure markets":
            "Struktur-M\u00e4rkte",
        "Implant manufacturing bonus":
            "Implantat-Fertigungsbonus",
        "On: portfolio shows the real hangar inventory. Off: derived from transactions.":
            "An: Portfolio zeigt echtes Hangar-Inventar. Aus: aus Transaktionen abgeleitet.",
        "Contract price applied: median ":
            "Contract-Preis \u00fcbernommen: Median ",
        "Searching public contracts across all of New Eden \u2026":
            "Suche \u00f6ffentliche Contracts in ganz New Eden \u2026",
        "No public contract found for this item \u2013 the sale price stays unchanged.":
            "Kein \u00f6ffentlicher Contract f\u00fcr dieses Item gefunden \u2013 Verkaufspreis bleibt unver\u00e4ndert.",
        "The cause is usually stock that was counted at freeze time and is gone by now (used/sold/counted as pipeline). The plan deliberately sticks to the frozen state so the shopping list stays stable \u2013 this preview is the honest counter-calculation.":
            "Ursache ist meist Bestand, der beim Einfrieren angerechnet wurde und inzwischen weg ist (verbraucht/verkauft/als Pipeline gez\u00e4hlt). Der Plan h\u00e4lt bewusst am Einfrier-Stand fest, damit die Einkaufsliste stabil bleibt \u2013 diese Vorschau ist die ehrliche Gegenrechnung.",
        "\u2192 Buy the shortfalls OR push the affected reaction runs.":
            "\u2192 Fehlmengen nachkaufen ODER die betroffenen Reaktions-Runs nachschieben.",
        "{name} has the lowest fees ({combined}% = {tax}% tax + {broker}% broker) and was applied. Comparison: {cmp}":
            "{name} hat die niedrigsten Geb\u00fchren ({combined}% = {tax}% Tax + {broker}% Broker) und wurde \u00fcbernommen. Vergleich: {cmp}",
        "Taken from EVE: Accounting {acc}, Broker Relations {br}, {n} standing values \u2013 saved automatically.":
            "Aus EVE \u00fcbernommen: Accounting {acc}, Broker Relations {br}, {n} Standing-Werte \u2013 automatisch gespeichert.",
        "Skills could not be read \u2013 the token does not have the new scopes yet. Please remove and re-link once in the Characters tab.":
            "Skills konnten nicht gelesen werden \u2013 der Token hat die neuen Scopes noch nicht. Bitte im Charaktere-Tab einmal entfernen und neu verkn\u00fcpfen.",
        "Error reading the skills: ":
            "Fehler beim Lesen der Skills: ",
        "For wallet, orders and portfolio you need at least one linked character. You can scan the Jita market without a character too (for scanner & deals).":
            "F\u00fcr Wallet, Orders und Portfolio brauchst du mindestens einen verkn\u00fcpften Charakter. Den Jita-Markt kannst du auch ohne Charakter scannen (f\u00fcr Scanner & Deals).",
        "Link character":
            "Charakter verkn\u00fcpfen",
        "Scan market only":
            "Nur Markt scannen",
        "only what is still missing":
            "nur was noch fehlt",
        'ON: only the material for the runs that are still OPEN – the list shrinks while you build (same calculation as „Check missing materials“).\nOFF: the full plan quantity, as on the freeze day.\nWhat you have already built into the next stage is NOT bought again.':
            'AN: nur das Material für die noch OFFENEN Runs – die Liste schrumpft beim Bauen (dieselbe Rechnung wie „Fehlendes Material prüfen“).\nAUS: die volle Planmenge wie am Einfrier-Tag.\nWas du schon in die nächste Stufe verbaut hast, wird NICHT noch einmal gekauft.',
        "Nothing left to buy \u2013 the remaining runs are covered.":
            "Nichts mehr zu kaufen \u2013 die restlichen Runs sind gedeckt.",
        "Nothing to copy - the materials tab is empty.":
            "Nichts zu kopieren - Materialien-Tab ist leer.",
        "Below target margin":
            "Unter Ziel-Marge",
        "{name}: after adjusting, the margin is {have} % \u2013 your target is {want} %.":
            "{name}: nach dem Nachbessern liegt die Marge bei {have} % \u2013 dein Ziel sind {want} %.",
        "You still earn on this, just less than planned. Adjusting again later pushes it down further.\n\nCopy anyway?":
            "Du verdienst weiter daran, nur weniger als geplant. Nochmaliges Nachbessern drueckt sie weiter.\n\nTrotzdem kopieren?",
        "Cancelled - {name} was NOT copied (below target margin).":
            "Abgebrochen - {name} wurde NICHT kopiert (unter Ziel-Marge).",
        "below \u00d8 %":
            "unter \u00d8 %",
        "Build margin %":
            "Bau-Marge %",
        "% above normal":
            "% \u00fcber Normal",
        "{n} items from the portfolio \u2713":
            "{n} Items aus dem Portfolio \u2713",
        "\u2795 Into the shopping list without demand ({n}): ":
            "\u2795 Ohne Nachfrage in die Einkaufsliste ({n}): ",
        "\u26a0 Not held by any character (only in open orders)":
            "\u26a0 Liegt bei keinem Charakter (nur in offenen Orders)",
        "Best-case producer: ME {me} % \u00b7 T2 rigs x nullsec \u00b7 invention skills V \u00b7 reaction only if cheaper than buying\n":
            "Best-Case-Produzent: ME {me} % \u00b7 T2-Rigs x Nullsec \u00b7 Invention-Skills V \u00b7 Reaktion nur wenn billiger als Kaufen\n",
        "  \u26a0 Without a price (as \u201e?\u201c in the list, so nothing shifts): ":
            "  \u26a0 Ohne Preis (als \u201e?\u201c in der Liste, damit nichts verrutscht): ",
        "FLOOR CALCULATION \u00b7 {name}\n":
            "BODEN-RECHNUNG \u00b7 {name}\n",
        "Material prices: current market snapshot (sell min)\n":
            "Materialpreise: aktueller Markt-Snapshot (sell min)\n",
        "Load now":
            "Jetzt laden",
        "Subtracts what already lies on your build structures per ESI.":
            "Zieht ab, was laut ESI schon auf deinen Bau-Strukturen liegt.",
        "Expand/collapse all levels in the run planner.":
            "Alle Ebenen im Runplaner auf-/zuklappen.",
        "\u26a0 THE MARKET IS BELOW YOUR MINIMUM PRICE \u2013 at this price you make a loss.":
            "\u26a0 MARKT LIEGT UNTER DEINEM MINDESTPREIS \u2013 zu diesem Preis machst du Verlust.",
        "\u26a0 Market is BELOW your minimum price":
            "\u26a0 Markt liegt UNTER deinem Mindestpreis",
        "  \u2013 not with frozen prices":
            "  \u2013 nicht bei eingefrorenen Preisen",
        "Material you already have, valued at min(purchase price, your own build cost) - what it costs you to replace it.":
            "Bereits vorhandenes Material, bewertet mit min(Kaufpreis, eigene Baukosten) - was es dich kostet, es zu ersetzen.",
        "At the pure purchase price it would be {isk} ({pct} %) - that difference is other producers' margin and does not belong in your cost.":
            "Zum reinen Kaufpreis w\u00e4ren es {isk} ({pct} %) - diese Differenz ist die Marge fremder Produzenten und geh\u00f6rt nicht in deine Kosten.",
        "\u00f7 {n} units":
            "\u00f7 {n} St\u00fcck",
        "Reset frozen stock":
            "Einfrier-Bestand neu setzen",
        "  \u2013 load assets first":
            "  \u2013 erst Assets laden",
        "Minimum build margin: (sale \u2212 build cost) / build cost. 10 %+ counts as usable, below that it hardly pays.":
            "Mindest-Bau-Marge: (Verkauf \u2212 Baukosten) / Baukosten. 10 %+ gilt als brauchbar, darunter lohnt es kaum.",
        "Blueprint not marked as owned":
            "Blaupause nicht als besessen markiert",
        "Total profit \u2013 total profit by build quantity (dots = efficiency quantity and recommendation)":
            "Gewinn gesamt \u2013 Gesamtgewinn je nach Baumenge (Punkte = Effizienz-Menge und Empfehlung)",
        "Total profit (ISK)":
            "Gewinn gesamt (ISK)",
        "Profitable up to {qty}, not beyond":
            "Profitabel bis {qty}, dar\u00fcber nicht mehr",
        "Optimiser \u2013 {name}":
            "Optimierer \u2013 {name}",
        "OPTIMAL BUILD QUANTITY \u2013 {name}":
            "OPTIMALE BAU-MENGE \u2013 {name}",
        "End product:": "Endprodukt:",
        "A bundle has several end products; the quantity curve is calculated "
        "for ONE of them at a time (with the bundle's settings for that "
        "product).":
            "Ein B\u00fcndel hat mehrere Endprodukte; die Mengenkurve wird f\u00fcr "
            "EINES davon gerechnet (mit den Einstellungen des B\u00fcndels f\u00fcr "
            "dieses Produkt).",
        "Sale price/unit:":
            "Verkaufspreis/Stk:",
        "Cargo hold/trip:":
            "Frachtraum/Fahrt:",
        "Calculate":
            "Berechnen",
        "No curve data calculated.":
            "Keine Kurvendaten berechnet.",
        "\u26a0 Error while calculating: ":
            "\u26a0 Fehler beim Berechnen: ",
        "Order-book-exact material cost \u2013 {name}":
            "Orderbuch-genaue Materialkosten \u2013 {name}",
        "ORDER-BOOK EXACT \u2013 {name} \u00d7{qty}":
            "ORDERBUCH-GENAU \u2013 {name} \u00d7{qty}",
        "\u2014 No order book":
            "\u2014 Kein Orderbuch",
        "Order-book proof \u2013 {name}":
            "Orderbuch-Nachweis \u2013 {name}",
        "Preset set \u2013 now \u201eFind blueprints\u201c.":
            "Preset gesetzt \u2013 jetzt \u201eBlaupausen suchen\u201c.",
        "Run \u201eLoad SDE\u201c first.":
            "Erst \u201eSDE laden\u201c.",
        "{hit}/{all} hits recalculated exactly ( marker) \u2713":
            "{hit}/{all} Treffer genau nachgerechnet (-Markierung) \u2713",
        "Error: ":
            "Fehler: ",
        "Capital mode":
            "Capital-Modus",
        "Manufacturing \u2014 structure & rigs determine material efficiency (job cost & build time follow)":
            "Fertigung \u2014 Struktur & Rigs bestimmen Material-Effizienz (Job-Kosten & Bauzeit folgen)",
        "Build reactions yourself":
            "Reaktionen selbst bauen",
        "Buy reactions":
            "Reaktionen kaufen",
        "Include invention":
            "Invention einrechnen",
        "Ignore invention":
            "Invention ignorieren",
        "Decryptor":
            "Decryptor",
        "All categories":
            "Alle Kategorien",
        "All races":
            "Alle Rassen",
        "Only items up to this sale price (0 = \u221e).":
            "Nur Items bis zu diesem Verkaufspreis (0 = \u221e).",
        "Ship name \u2026":
            "Schiffs-Name \u2026",
        "Load contract prices (all of New Eden)":
            "Contract-Preise laden (ganz New Eden)",
        "\u2699 End product ME/TE ({name})":
            "\u2699 Endprodukt-ME/TE ({name})",
        "ME:":
            "ME:",
        "TE:":
            "TE:",
        "Structure: ":
            "Struktur: ",
        "Planned certainty:":
            "Geplante Sicherheit:",
        "\u2014 Automatic: weakest Inv character \u2014":
            "\u2014 Automatisch: schw\u00e4chster Inv-Charakter \u2014",
        "Automatic: the run planner spreads the invention jobs over ALL characters with the Inv tick, so the plan calculates with the weakest of them \u2013 otherwise you end up with too few T2 copies. Pick one character here if only that one invents, or untick Inv for badly skilled characters.":
            "Automatisch: der Runplaner verteilt die Invention-Jobs auf ALLE Charaktere mit Inv-Haken, deshalb rechnet der Plan mit dem schw\u00e4chsten von ihnen \u2013 sonst hast du am Ende zu wenig T2-Kopien. W\u00e4hle hier einen Charakter, wenn nur der erfindet, oder nimm schlecht geskillten Charakteren den Inv-Haken weg.",
        "The weakest character with the Inv tick decides: <b>{name}</b> has no usable invention skills for this blueprint (or they are not loaded). Untick Inv for this character or load the job slots.":
            "Der schw\u00e4chste Charakter mit Inv-Haken entscheidet: <b>{name}</b> hat f\u00fcr diese Blaupause keine brauchbaren Invention-Skills (oder sie sind nicht geladen). Nimm diesem Charakter den Inv-Haken weg oder lade die Job-Slots.",
        "\u00d7{n} per attempt":
            "\u00d7{n} je Versuch",
        "{name} Blueprint":
            "{name} Blueprint",
        "Success chance":
            "Erfolgschance",
        "ME":
            "ME",
        "TE":
            "TE",
        "{pct} % covered\n":
            "{pct} % gedeckt\n",
        "Nothing to build yourself (all bought?).":
            "Nichts selbst zu bauen (alles Kauf?).",
        "Press this: {n} item(s) show a job that none of your blueprint copies can run, e.g. {name}: {j} runs in one job, your largest copy has {k}. This frozen plan still uses the blueprints you had when you froze it.":
            "Drück hier: Bei {n} Item(s) steht ein Job, den keine deiner Blaupausen-Kopien schafft, z. B. {name}: {j} Runs in einem Job, deine größte Kopie hat {k}. Dieser eingefrorene Plan rechnet noch mit den Blaupausen von damals.",
        "{name}: {runs} runs in {n} jobs (":
            "{name}: {runs} Runs in {n} Jobs (",
        "\u2139  Not planned \u2013 buying cheaper / stock covers ":
            "\u2139  Nicht eingeplant \u2013 Kauf billiger / Bestand deckt ",
        "({n} buildable items)":
            "({n} baubare Items)",
        "Build plan \u2013 {name}":
            "Bauplan \u2013 {name}",
        "= {r} run(s) with {n} units":
            "= {r} Run(s) \u00e0 {n} Stk",
        "Runs/BPC:":
            "Runs/BPC:",
        "Plan frozen ":
            "Plan eingefroren ",
        " \u00b7 profit live":
            " \u00b7 Gewinn live",
        "Bought on {d} \u2013 prices frozen":
            "Eingekauft am {d} \u2013 Preise eingefroren",
        "Freeze plan \u2013 then buy":
            "Plan einfrieren \u2013 dann kaufen",
        "Order-book exact":
            "Orderbuch-genau",
        "Order-book exact":
            "Orderbuch-genau",
        "Load contract prices (New Eden)":
            "Contract-Preise laden (New Eden)",
        "  \u2013 not for bundles": "  \u2013 nicht bei B\u00fcndeln",
        "A bundle sells its end products one by one at their own hub prices; "
        "a contract price per end product is not supported yet. Open the "
        "single build plan of that product for it.":
            "Ein B\u00fcndel verkauft seine Endprodukte einzeln zu ihren eigenen "
            "Hub-Preisen; ein Contract-Preis je Endprodukt wird noch nicht "
            "unterst\u00fctzt. Daf\u00fcr den Einzel-Bauplan des Produkts \u00f6ffnen.",
        "Sell in:":
            "Verkauf in:",
        "\u2014 global \u2014":
            "\u2014 global \u2014",
        "\u2014 global \u2014 (skills not loaded)":
            "\u2014 global \u2014 (Skills nicht geladen)",
        "Details":
            "Details",
        "Action":
            "Aktion",
        "unit":
            "Stk",
        "Cost":
            "Kosten",
        "Invested":
            "Investiert",
        "Build (category / component)":
            "Bauen (Kategorie / Komponente)",
        "Tick build characters in the setup + \u201eLoad skills\u201c.":
            "Bau-Charaktere im Setup ankreuzen + \u201eSkills laden\u201c.",
        "Character / item / material":
            "Charakter / Item / Material",
        "Blueprints":
            "Blaupausen",
        "Time":
            "Zeit",
        "Copy blueprint name":
            "Blueprint-Name kopieren",
        "Copy all blueprint names":
            "Alle Blueprint-Namen kopieren",
        "Loading ESI blueprint ownership \u2026":
            "Lade ESI-Blueprint-Besitz \u2026",
        "Expand/collapse all category groups.":
            "Alle Kategorie-Gruppen auf-/zuklappen.",
        "Clear":
            "Leeren",
        "  (end product)":
            "  (Endprodukt)",
        "Invention ({n} jobs)":
            "Invention ({n} Jobs)",
        " \u2013 invention attempts":
            " \u2013 Invention-Versuche",
        "   ({n} jobs)":
            "   ({n} Jobs)",
        "of which {isk} from stock":
            "davon {isk} aus Bestand",
        "Plan frozen on {d} \u2013 structure, quantities + run planner fixed; progress from ESI jobs, profit live.":
            "Plan eingefroren am {d} \u2013 Struktur, Mengen + Runplaner fest; Fortschritt aus ESI-Jobs, Gewinn live.",
        "Frozen on {d} \u2013 costs fixed, sale price + build progress live.":
            "Eingefroren am {d} \u2013 Kosten fest, Verkaufspreis + Baufortschritt live.",
        " ({n} items)":
            " ({n} Items)",
        "\u25C8 TIP":
            "\u25C8 TIPP",
        "Error while loading: ":
            "Fehler beim Laden: ",
        "Recalculation failed: ":
            "Neu berechnen fehlgeschlagen: ",
        "Own trip:":
            "Eigene Fahrt:",
        "Freight in decision":
            "Fracht mitentscheiden",
        "Total amount:":
            "Betrag gesamt:",
        "Save build plan":
            "Bauplan speichern",
        "Name of the build plan:":
            "Name des Bauplans:",
        "Build plan already exists":
            "Bauplan existiert bereits",
        "Ready.":
            "Bereit.",
        "Load sell-order prices":
            "Verkaufsorder-Preise laden",
        "Numbers in the cockpit":
            "Zahlen im Cockpit",
        "Container toggle failed: ":
            "Container-Umschalten fehlgeschlagen: ",
        "Show history":
            "Verlauf anzeigen",
        " days":
            " Tage",
        "Show all":
            "Alle anzeigen",
        "Only items from this sell price up.":
            "Nur Items ab diesem Sell-Preis.",
        "Scanning {hub} \u2026":
            "Scanne {hub} \u2026",
        "Scan cancelled.":
            "Scan abgebrochen.",
        "Scan cancelled / empty.":
            "Scan abgebrochen / leer.",
        "Structure scan error (access/scope/ID?): ":
            "Struktur-Scan-Fehler (Zugang/Scope/ID?): ",
        "Recipes + categories loaded. ":
            "Baurezepte + Kategorien geladen. ",
        "Now \u201eFind blueprints\u201c.":
            "Jetzt \u201eBlaupausen suchen\u201c.",
        "Analysing \u2026 {d}/{n}":
            "Analysiere \u2026 {d}/{n}",
        "Too few hits ({n}) \u2013 extra round {r}/3 \u2026":
            "Zu wenige Treffer ({n}) \u2013 Zusatzrunde {r}/3 \u2026",
        "(load recipes first)":
            "(erst \u201eSDE laden\u201c)",
        "Gold search cancelled.":
            "Gold-Suche abgebrochen.",
        "Gold search done.":
            "Gold-Suche fertig.",
        "Gold search error: ":
            "Gold-Suche Fehler: ",
        "Preset set \u2013 now \u201eLoad deals\u201c.":
            "Preset gesetzt \u2013 jetzt \u201eDeals laden\u201c.",
        "\u2192 selection into the shopping list ({n} items)":
            "\u2192 Auswahl in die Einkaufsliste ({n} Items)",
        "Only items from this current sell price up.":
            "Nur Items ab diesem aktuellen Sell-Preis.",
        "\u2014 none (ignore skills) \u2014":
            "\u2014 keiner (Skills ignorieren) \u2014",
        "Load own BPCs":
            "Eigene T2-BPCs laden",
        "Buy datacores":
            "Datacores kaufen",
        "Buy decryptors":
            "Decryptoren kaufen",
        "\u2022 Own selection":
            "\u2022 Eigene Auswahl",
        "Implant":
            "Implantat",
        "No implant":
            "Kein Implantat",
        "System: {sys}  \u00b7  manufacturing cost index: {idx} %  (live from ESI)  \u00b7  facility tax: {ftax} %  \u00b7  + 4 % SCC (fixed)":
            "System: {sys}  \u00b7  Fertigungs-Kosten-Index: {idx} %  (live aus ESI)  \u00b7  Facility-Tax: {ftax} %  \u00b7  + 4 % SCC (fix)",
        "System index error (structure access?): ":
            "System-Index-Fehler (Struktur-Zugang?): ",
        # RAIL-KNOEPFE: alter Namensstand (Nutzer 22.09.2026, "gehe zurueck
        # auf alten Namensstand fuer Multibuildplan und Build plan"). Die
        # "Create ..."-Eintraege vom selben Tag sind wieder raus - ein
        # verwaister Katalogeintrag laesst aa235/aa257 rot laufen.
        "New build plan":
            "Neuer Bauplan",
        "No item with this exact name \u2013 pick one from the list.":
            "Kein Item mit genau diesem Namen \u2013 w\u00e4hle eins aus der Liste.",
        "The item list is still loading \u2013 try again in a moment.":
            "Die Item-Liste l\u00e4dt noch \u2013 versuch es gleich noch einmal.",
        "Search blueprint / item:":
            "Blaupause / Item suchen:",
        "Stock (ESI): state unknown":
            "Bestand (ESI): Stand unbekannt",
        "completed by hand \u2713":
            "von Hand abgeschlossen \u2713",
        "{pct} % \u00b7 {b}/{q} built":
            "{pct} % \u00b7 {b}/{q} gebaut",
        "{b}/{q} built":
            "{b}/{q} gebaut",
        " (shared)":
            " (geteilt)",
        "MY BLUEPRINTS":
            "MEINE BLUEPRINTS",
        "Blueprint name \u2026":
            "Blueprint-Name \u2026",
        "Show original blueprints (unlimited runs).":
            "Original-Blaupausen (unbegrenzte Runs) anzeigen.",
        "Show copies (limited runs).":
            "Kopien (begrenzte Runs) anzeigen.",
        "\u26A0 Show missing":
            "\u26A0 Fehlende",
        "Count":
            "Anzahl",
        "Build cost/unit":
            "Baukosten/Stk",
        "Sale/unit":
            "Verkauf/Stk",
        "ISK/h":
            "ISK/Std",
        "Opt. quantity":
            "Opt. Menge",
        "Location":
            "Standort",
        "sell order":
            "Sell-Order",
        "{n} unit(s) at your purchase price, the other {m} at the build cost per unit from your build plan(s): {plaene}.":
            "{n} St\u00fcck zu deinem Einkaufspreis, die \u00fcbrigen {m} zu den Baukosten je St\u00fcck aus deinem Bauplan / deinen Baupl\u00e4nen: {plaene}.",
        "Source": "Herkunft",
        "Built": "Gebaut",
        "{m} built + {n} bought": "{m} gebaut + {n} gekauft",
        "Built = the price is the build cost of your build plan(s). \u201e12 built + 6 bought\u201c = that many units count at the build cost and that many at their purchase price. Click the header to sort built items together.":
            "Gebaut = der Preis sind die Baukosten aus deinem Bauplan / deinen Baupl\u00e4nen. \u201e12 gebaut + 6 gekauft\u201c = so viele St\u00fcck z\u00e4hlen zu den Baukosten und so viele zu ihrem Kaufpreis. Ein Klick auf den Spaltenkopf stellt Gebautes zusammen.",
        "Build cost per unit from your build plan(s): {plaene}.":
            "Baukosten je St\u00fcck aus deinem Bauplan / deinen Baupl\u00e4nen: {plaene}.",
        "Estimate: at least one of these plans was closed without freezing.":
            "Sch\u00e4tzung: mindestens einer dieser Pl\u00e4ne wurde ohne Einfrieren abgeschlossen.",
        "Own price": "Eigener Preis",
        "Year average": "Jahresschnitt",
        "\u201eNext\u201c skips it.": '„Weiter“ überspringt sie.',
        "Your purchase price is only estimated (year average).":
            "Dein Einkaufspreis ist nur gesch\u00e4tzt (Jahresschnitt).",
        "\u25cf estimated cost": "\u25cf Einkauf gesch\u00e4tzt",
        "\u26a0 below year average": "\u26a0 unter Jahresschnitt",
        "Below the year average": "Unter dem Jahresschnitt",
        "This is only a guide, not a sure loss.": "Das ist nur ein Anhaltspunkt, kein sicherer Verlust.",
        "Cancelled - {name} was NOT copied (below the year average).":
            "Abgebrochen - {name} wurde NICHT kopiert (unter dem Jahresschnitt).",
        "Your purchase price is not known. After fees this price is {pct} % compared with the year average of {preis}.":
            "Dein Einkaufspreis ist nicht bekannt. Nach Geb\u00fchren liegt dieser Preis bei {pct} % gegen\u00fcber dem Jahresschnitt von {preis}.",
        "Estimated: Eve MoMa does not know what you paid. This is the middle daily price in Jita over the last 365 days. As soon as a purchase, a build plan or your own price is known, that counts instead. Not part of Profits.":
            "Gesch\u00e4tzt: Eve MoMa wei\u00df nicht, was du bezahlt hast. Das ist der mittlere Tagespreis in Jita der letzten 365 Tage. Sobald ein Kauf, ein Bauplan oder dein eigener Preis bekannt ist, gilt der. Z\u00e4hlt nicht in Profits.",
        "Eve MoMa does not mark it as SELL \u2013 the column \u201eBest sale\u201c shows the price for your target margin above the year average.":
            "Eve MoMa markiert es nicht als VERKAUFEN \u2013 die Spalte \u201eOptimaler Verkauf\u201c zeigt den Preis f\u00fcr deine Ziel-Marge \u00fcber dem Jahresschnitt.",
        "Set own price\u2026": "Eigenen Preis eintragen\u2026",
        "Change own price ({price})\u2026": "Eigenen Preis \u00e4ndern ({price})\u2026",
        "{n} of the {m} sold units count with your own price.": "{n} der {m} verkauften St\u00fcck rechnen mit deinem eigenen Preis.",
        "Remove own price": "Eigenen Preis entfernen",
        "Your own price for {name}: {price} per unit.":
            "Dein eigener Preis f\u00fcr {name}: {price} je St\u00fcck.",
        "Your own price for {name} is removed.":
            "Dein eigener Preis f\u00fcr {name} ist entfernt.",
        "That is not a price \u2013 nothing was changed.":
            "Das ist kein Preis \u2013 es wurde nichts ge\u00e4ndert.",
        "What is one unit of {name} worth to you as a cost?\n\nYou can type 8500000000 or 8.5b. Freight is not added. The price counts for all your characters, until Eve MoMa knows a purchase or a build cost itself. In Profits it counts for sales from now on.":
            "Mit welchen Kosten soll ein St\u00fcck {name} rechnen?\n\nDu kannst 8500000000 oder 8.5b tippen. Fracht kommt nicht dazu. Der Preis gilt f\u00fcr alle deine Charaktere, bis Eve MoMa selbst einen Kauf oder Baukosten kennt. In Profits z\u00e4hlt er f\u00fcr Verk\u00e4ufe ab jetzt.",
        "Your own price, entered by right-click. It counts for all units without a known purchase or build cost; units with a known purchase keep their price. Freight is not added.":
            "Dein eigener Preis, per Rechtsklick eingetragen. Er gilt f\u00fcr alle St\u00fccke ohne bekannten Kauf oder Baukosten; St\u00fccke mit bekanntem Kauf behalten ihren Preis. Fracht kommt nicht dazu.",
        "Only items with a known cost and price. {n} item(s) worth {value} are not counted.":
            "Nur Items mit bekannten Kosten und Preis. {n} Item(s) im Wert von {value} z\u00e4hlen nicht mit.",
        "Purchase price from {name}, the only one of your characters who bought the units you have.":
            "Einkaufspreis von {name} \u2013 kein anderer deiner Charaktere hat die vorhandenen St\u00fccke gekauft.",
        "Purchase price from your other characters \u2013 this character did not buy the item itself.":
            "Einkaufspreis von deinen anderen Charakteren \u2013 dieser Charakter hat das Item nicht selbst gekauft.",
        "Margin of YOUR sell order at {preis} (after sales tax and broker fee) \u2013 not at the hub price.":
            "Marge DEINER Sell-Order zu {preis} (nach Sales Tax und Broker Fee) \u2013 nicht zum Hub-Preis.",
        "Right-click: copy the price for your target margin, or the break-even price.":
            "Rechtsklick: den Preis f\u00fcr deine Ziel-Marge oder den Break-even-Preis kopieren.",
        "Copy price for {pct} % margin ({preis})":
            "Preis f\u00fcr {pct} % Marge kopieren ({preis})",
        "Margin after freight of {isk} per unit (units bought somewhere else than where this order stands). Without freight: {ohne}.":
            "Marge nach Fracht von {isk} je St\u00fcck (St\u00fccke, die woanders gekauft wurden, als diese Order steht). Ohne Fracht: {ohne}.",
        "Purchase matched by quantity: {n} \u00d7 {preis} bought by {name} on {tag}.":
            "Einkauf \u00fcber die Menge zugeordnet: {n} \u00d7 {preis}, gekauft von {name} am {tag}.",
        "Broker fee paid on that buy order: {isk} per unit (included).":
            "Auf diese Kauf-Order gezahlte Broker Fee: {isk} je St\u00fcck (eingerechnet).",
        "Purchase price unknown \u2013 Eve MoMa knows the purchase of only {n} of {m} units. The rest was built, looted or came another way, so no price and no margin is shown.":
            "Einkaufspreis unbekannt \u2013 Eve MoMa kennt den Einkauf von nur {n} von {m} St\u00fcck. Der Rest wurde gebaut, erbeutet oder kam anders dazu, deshalb steht hier kein Preis und keine Marge.",
        "Until then it does not count as a trade: no margin, and it is not part of your profit.":
            "Bis dahin z\u00e4hlt es nicht als Handel: keine Marge, und es steht nicht in deinem Gewinn.",
        "{pct} auto":
            "{pct} auto",
        "If the field shows \u201eauto\u201c, Eve MoMa has read the fee from your own wallet (broker fee bookings of orders you placed in this structure) \u2013 you only need to type a value if it is wrong.":
            "Steht im Feld \u201eauto\u201c, hat Eve MoMa die Geb\u00fchr aus deinem eigenen Wallet gelesen (Broker-Buchungen von Orders, die du in dieser Struktur eingestellt hast) \u2013 einen Wert musst du nur eintippen, wenn er falsch ist.",
        "Fees at the place of the order: sales tax {steuer} %, broker fee {broker} %.":
            "Geb\u00fchren am Ort der Order: Sales Tax {steuer} %, Broker Fee {broker} %.",
        "Copy break-even price ({preis})":
            "Break-even-Preis kopieren ({preis})",
        "{price} for {name} copied \u2013 at this price your sell order earns {pct} % after sales tax and broker fee.":
            "{price} f\u00fcr {name} kopiert \u2013 zu diesem Preis bringt deine Sell-Order {pct} % nach Sales Tax und Broker Fee.",
        "{price} for {name} copied \u2013 at this price your sell order breaks even after sales tax and broker fee.":
            "{price} f\u00fcr {name} kopiert \u2013 zu diesem Preis geht deine Sell-Order nach Sales Tax und Broker Fee genau auf (kein Gewinn, kein Verlust).",
        "In game: right-click the order, \u201emodify\u201c and paste. Changing the order costs a relist fee of about {fee} ({n} units) \u2013 it is already included in this price.":
            "Im Spiel: Rechtsklick auf die Order, \u201emodify\u201c und einf\u00fcgen. Das \u00c4ndern der Order kostet eine Relist-Geb\u00fchr von etwa {fee} ({n} St\u00fcck) \u2013 sie ist in diesem Preis schon enthalten.",
        "Against the hub price it would be {hub}.":
            "Gegen den Hub-Preis w\u00e4ren es {hub}.",
        "{hangar} in your hangar + {markt} in your sell orders.":
            "{hangar} in deinem Hangar + {markt} in deinen Sell-Orders.",
        "All {markt} are in your sell orders \u2013 none of it is in your hangar.":
            "Alle {markt} stehen in deinen Sell-Orders \u2013 nichts davon liegt in deinem Hangar.",
        "The cockpit counts only the hangar part: what is in sell orders is already counted under \u201eIn sell orders\u201c.":
            "Das Cockpit z\u00e4hlt nur den Hangar-Teil: was in Sell-Orders steht, ist dort schon unter \u201eIn Sell-Orders\u201c gez\u00e4hlt.",
        "Loading blueprints \u2026":
            "Lade Blueprints \u2026",
        "  \u26a0 Missing-blueprints search failed: ":
            "  \u26a0 Fehlende-Blueprints-Suche fehlgeschlagen: ",
        "MY STRUCTURES":
            "MEINE STRUKTUREN",
        "Edit":
            "Bearbeiten",
        "\u2013 auto (best per build plan) \u2013":
            "\u2013 Auto (beste je Bauplan) \u2013",        "Type a system \u2026":
            "System tippen \u2026",
        "Save":
            "Speichern",
        "{n}\u00d7 BP":
            "{n}\u00d7 BP",
        "Category data missing \u2013 \u201eLoad SDE\u201c.":
            "Kategorie-Daten fehlen \u2013 \u201eSDE laden\u201c.",
        "Calculating build profits \u2026":
            "Berechne Bau-Gewinne \u2026",
        "Searching capital ships + calculating build cost \u2026":
            "Suche Capital-Schiffe + berechne Baukosten \u2026",
        "Discount %":
            "Rabatt %",
        "\u26a0 Error while loading: ":
            "\u26a0 Fehler beim Laden: ",
        "\u2713 in the list":
            "\u2713 in der Liste",
        "Not at the hub chosen at the top \u2013 SELL is only shown for what lies there. Pick the hub where this item lies to see if it is ready to sell.":
            "Liegt nicht am oben gew\u00e4hlten Hub \u2013 SELL gibt es nur f\u00fcr das, was dort liegt. W\u00e4hle den Hub, an dem dieses Item liegt, dann siehst du, ob es verkaufsbereit ist.",
        "Bought at this place - your own purchase price. The other units of this item are priced separately.":
            "An diesem Ort gekauft - dein eigener Einkaufspreis. Die anderen St\u00fcck dieses Items haben ihren eigenen Preis.",
        "Empty the shopping list?":
            "Die Einkaufsliste leeren?",
        "Needed by: {liste}.":
            "Gebraucht von: {liste}.",
        "Loads wallet, assets, open orders and live prices of your characters from EVE again. MoMa does this by itself when you open the Portfolio and the data is older than 30 minutes.":
            "L\u00e4dt Wallet, Bestand, offene Orders und Live-Preise deiner Charaktere neu aus EVE. MoMa macht das von selbst, wenn du das Portfolio \u00f6ffnest und die Daten \u00e4lter als 30 Minuten sind.",
        "(\u2212{n}): the sell orders at this hub do not hold that many \u2013 {n} are missing.":
            "(\u2212{n}): so viele St\u00fcck stehen an diesem Hub nicht in Sell-Orders \u2013 {n} fehlen.",
        "Buy at this hub?":
            "An diesem Hub kaufen?",
        "Do you want to buy at {hub}?":
            "Willst du in {hub} kaufen?",
        "Prices and available quantities in this list are those of {hub}. If you buy somewhere else, answer No and choose that hub at the top (it is blinking), then copy again.":
            "Preise und verf\u00fcgbare Mengen dieser Liste gelten f\u00fcr {hub}. Kaufst du woanders, antworte Nein und w\u00e4hle den Hub oben (er blinkt), dann kopiere erneut.",
        "Sell at this hub?":
            "An diesem Hub verkaufen?",
        "Do you want to sell at {hub}?":
            "Willst du in {hub} verkaufen?",
        "The prices in this list are those of {hub}. If you sell somewhere else, answer No and choose that hub at the top (it is blinking), then copy again.":
            "Die Preise dieser Liste gelten f\u00fcr {hub}. Verkaufst du woanders, antworte Nein und w\u00e4hle den Hub oben (er blinkt), dann kopiere erneut.",
        "{n} of {total} rows have no price at this hub \u2013 not in the total":
            "{n} von {total} Zeilen ohne Preis an diesem Hub \u2013 nicht in der Summe",
        "These items have no sell orders at the hub chosen at the top (or their prices are not loaded yet) \u2013 their rows show \u201e\u2014\u201c and count as 0. At another hub the list can cost far more.":
            "F\u00fcr diese Items gibt es am oben gew\u00e4hlten Hub keine Sell-Orders (oder ihre Preise sind noch nicht geladen) \u2013 ihre Zeilen zeigen \u201e\u2014\u201c und z\u00e4hlen mit 0. An einem anderen Hub kann die Liste viel mehr kosten.",
        "With market depth: every bought material is priced over the real sell orders at {hub}, not at the single cheapest price.":
            "Mit Markttiefe: jedes gekaufte Material ist \u00fcber die echten Sell-Orders in {hub} bepreist, nicht mit dem einen g\u00fcnstigsten Preis.",
        "Order books from {zeit}.":
            "Orderb\u00fccher von {zeit}.",
        "\u2139 Quantities calculated live, order book prices from when the plan was opened (at quantity {qty}). Reopen the plan or use Tools \u2192 \u201eOrder-book exact\u201c for fresh prices.":
            "\u2139 Mengen live gerechnet, Orderbuch-Preise vom \u00d6ffnen des Plans (bei Menge {qty}). F\u00fcr frische Preise den Plan neu \u00f6ffnen oder Tools \u2192 \u201eOrderbuch-genau\u201c.",
        "Frozen with market depth: the material cost includes {mehr} more than the cheapest price \u00d7 quantity.":
            "Eingefroren mit Markttiefe: die Materialkosten enthalten {mehr} mehr als g\u00fcnstigster Preis \u00d7 Menge.",
        "Frozen at the cheapest price per material, without a market-depth surcharge. Plans frozen before market depth was built in stay like this until you unfreeze and freeze them again.":
            "Eingefroren mit dem g\u00fcnstigsten Preis je Material, ohne Zuschlag f\u00fcr die Markttiefe. Pl\u00e4ne, die vor dem Einbau der Markttiefe eingefroren wurden, bleiben so, bis du sie auftaust und neu einfrierst.",
        "Cheapest price \u00d7 quantity, WITHOUT market depth: the order books are not loaded (no connection, or still loading). They are fetched every time the plan opens; Tools \u2192 \u201eOrder-book exact\u201c fetches them again.":
            "G\u00fcnstigster Preis \u00d7 Menge, OHNE Markttiefe: die Orderb\u00fccher sind nicht geladen (keine Verbindung oder noch am Laden). Sie werden bei jedem \u00d6ffnen des Plans geholt; Tools \u2192 \u201eOrderbuch-genau\u201c holt sie erneut.",
        "Not available while a buy hub is chosen under \u201eBuy from\u201c (Multi-Hub card): there each hub has its own choice of sell or buy orders.":
            "Nicht verf\u00fcgbar, solange unter \u201eBuy from\u201c ein Kauf-Hub gew\u00e4hlt ist (Karte Multi-Hub): dort hat jeder Hub seine eigene Wahl zwischen Sell- und Buy-Orders.",
        "The order books are still loading \u2013 freeze again in a few seconds.":
            "Die Orderb\u00fccher laden noch \u2013 friere in ein paar Sekunden noch einmal ein.",
        "Not frozen: the order books are still loading. Frozen now, the plan would keep the cheapest price without market depth.":
            "Nicht eingefroren: die Orderb\u00fccher laden noch. Jetzt eingefroren, hielte der Plan den g\u00fcnstigsten Preis ohne Markttiefe fest.",
        "\u26a0 {n} item(s) on this list have a best buy order far below the sell price (e.g. {wer}). An order at that price may never fill - check before you rely on it.":
            "\u26a0 Bei {n} Item(s) dieser Liste liegt die beste Buy-Order weit unter dem Sell-Preis (z. B. {wer}). Eine Order zu diesem Preis f\u00fcllt sich vielleicht nie - pr\u00fcfe das, bevor du dich darauf verl\u00e4sst.",
        "Buy mode: every bought material is priced with your own buy order (one tick above the best buy order, plus broker fee); where no cheaper buy order exists, at the sell price. No market depth.":
            "Buy-Modus: jedes gekaufte Material ist mit deiner eigenen Buy-Order bewertet (ein Tick \u00fcber der besten Buy-Order, plus Broker Fee); wo es keine g\u00fcnstigere Buy-Order gibt, zum Sell-Preis. Keine Markttiefe.",
        "Plan is set to buy orders":
            "Plan steht auf Buy-Orders",
        "This build plan is calculated for your own buy orders (switch \u201eBuy\u201c). Its shopping list is not meant for buying right away: in Multibuy large quantities eat into the sell orders and cost more than the plan shows.\n\nCopy for Multibuy anyway?":
            "Dieser Bauplan ist f\u00fcr deine eigenen Buy-Orders gerechnet (Schalter \u201eBuy\u201c). Seine Einkaufsliste ist nicht f\u00fcr den Sofortkauf gedacht: im Multibuy fressen sich gro\u00dfe Mengen in die Sell-Orders und kosten mehr, als der Plan zeigt.\n\nTrotzdem f\u00fcr Multibuy kopieren?",
        "Nothing copied. For buying right away, switch the build plan to \u201eSell\u201c first.":
            "Nichts kopiert. F\u00fcr den Sofortkauf stelle den Bauplan zuerst auf \u201eSell\u201c.",
        "Refreshing item names \u2026":
            "Item-Namen werden aufgefrischt \u2026",
        "\u26a0 {n} name(s) are used by two different items in EVE ({names}) \u2013 check in the game that the right one was inserted.":
            "\u26a0 {n} Name(n) tragen in EVE zwei verschiedene Items ({names}) \u2013 pr\u00fcfe im Spiel, dass das richtige eingesetzt wurde.",
        "buy {n} (cheap orders)":
            "{n} kaufen (g\u00fcnstige Orders)",
        "the rest is built ({n} units)":
            "der Rest wird gebaut ({n} St\u00fcck)",
        "Decided with the order book: the cheapest sell orders ({n} units) cost less than building, so the plan buys them. Beyond that the orders cost more than building - the plan builds the rest itself (see run planner).":
            "Mit dem Orderbuch entschieden: die g\u00fcnstigsten Sell-Orders ({n} St\u00fcck) kosten weniger als der Eigenbau, der Plan kauft sie. Dar\u00fcber kosten die Orders mehr als der Eigenbau - den Rest baut der Plan selbst (siehe Run planner).",
        "Decided with the order book: only a small part is on offer at the cheapest price - over the whole quantity buying costs more than building, so the plan builds it.":
            "Mit dem Orderbuch entschieden: zum g\u00fcnstigsten Preis wird nur ein kleiner Teil angeboten - \u00fcber die ganze Menge kostet der Kauf mehr als der Eigenbau, der Plan baut es.",
        "Build or buy is decided with the order book too: {n} item(s) are built from the point where the sell orders cost more than building (saves {isk}).":
            "Bauen oder Kaufen entscheidet auch das Orderbuch: {n} Item(s) werden ab der Stelle gebaut, an der die Sell-Orders mehr kosten als der Eigenbau (spart {isk}).",
        "More order book prices \u2026":
            "Weitere Orderbuch-Preise \u2026",
        "In-game Multibuy window: up to {x}":
            "Multibuy-Fenster im Spiel: bis zu {x}",
        "The Multibuy window in EVE prices every item at the most expensive order needed, times the whole quantity. \u201eTotal cost\u201c here adds up every sell order at its own price \u2013 so the window shows more. Only rows that \u201eCopy multibuy\u201c copies are counted.":
            'Das Multibuy-Fenster in EVE rechnet jedes Item mit der teuersten nötigen Order mal der ganzen Menge. „Gesamtkosten“ hier zählt jede Sell-Order zu ihrem eigenen Preis – deshalb zeigt das Fenster mehr. Gezählt sind nur Zeilen, die „Multibuy kopieren“ kopiert.',
        "Material of the shopping list at buy order prices (one tick above the best buy order) plus broker fee. No market depth: you are the order yourself.":
            "Material der Einkaufsliste zu Buy-Order-Preisen (ein Tick \u00fcber der besten Buy-Order) plus Broker-Geb\u00fchr. Keine Markttiefe: du bist selbst die Order.",
        "Material (buy orders, incl. {isk} broker fee)":
            "Material (Buy-Orders, inkl. {isk} Broker Fee)",
        "Material (buy orders)":
            "Material (Buy-Orders)",
        "Copied with the prices of {hub} \u2013 if you sell somewhere else, choose that hub at the top (it is blinking) and copy again.":
            "Mit den Preisen von {hub} kopiert \u2013 verkaufst du woanders, w\u00e4hle den Hub oben (er blinkt) und kopiere erneut.",
        "Copied for {hub} \u2013 if you buy somewhere else, choose that hub at the top (it is blinking) and copy again.":
            "F\u00fcr {hub} kopiert \u2013 kaufst du woanders, w\u00e4hle den Hub oben (er blinkt) und kopiere erneut.",
        "Your stock is still loading \u2013 freeze again in a few seconds.":
            "Dein Bestand l\u00e4dt noch \u2013 in ein paar Sekunden noch einmal einfrieren.",
        "Not frozen: the plan is still loading your stock from EVE. Frozen now, it would plan to buy what you already own. Try again in a few seconds.":
            "Nicht eingefroren: der Plan l\u00e4dt deinen Bestand noch aus EVE. Jetzt eingefroren, w\u00fcrde er einplanen, was du schon besitzt. Versuch es in ein paar Sekunden noch einmal.",
        "Loading your stock from EVE \u2026":
            "Dein Bestand wird aus EVE geladen \u2026",
        "Buy order":
            "Buy-Order",
        
        "How many days of sales the share is taken from. Counts for all items: Daytrade, Swing Trade, Regional Trading and items you added yourself. 1 = one day, for a quick turnover.":
            "Aus wie vielen Tagen Verkauf der Anteil gerechnet wird. Gilt f\u00fcr alle Items: Daytrade, Swing Trade, Regional Trading und selbst hinzugef\u00fcgte. 1 = ein Tag, f\u00fcr schnellen Umschlag.",
        "of what sells in":
            "vom Verkauf in",
        "day(s)":
            "Tag(en)",
        "Copy quantity to the clipboard.":
            "Menge ins Clipboard kopieren.",
        "Loading open orders + market prices ({hub}) \u2026":
            "Lade offene Orders + Marktpreise ({hub}) \u2026",
        "Buy orders ({n} to adjust)":
            "Buy-Orders ({n} nachbessern)",
        "Sell orders ({n} to adjust)":
            "Sell-Orders ({n} nachbessern)",
        "Loss warning":
            "Verlust-Warnung",
        "Current sell prices loaded ({n} items).":
            "Aktuelle Sell-Preise geladen ({n} Items).",
        "No usable rows.":
            "Keine verwertbaren Zeilen.",
        "Fetch failed: ":
            "Abruf fehlgeschlagen: ",
        "Buy-order suggestion \u2013 {name}":
            "Buy-Order-Vorschlag \u2013 {name}",
        "   \u00b7   flow \u2248 {isk}/day":
            "   \u00b7   Durchfluss \u2248 {isk}/Tag",
        "Loading order depth ({hub}) \u2026":
            "Lade Order-Tiefe ({hub}) \u2026",
        "Order depth & daily volume loaded.":
            "Order-Tiefe & Tagesvolumen geladen.",
        "Revenue":
            "Umsatz",
        "Profit (net)":
            "Gewinn (netto)",
        "All":
            "Alle",
        "Everything":
            "Alles",
        "Last 30 days":
            "Letzte 30 Tage",
        "Last 90 days":
            "Letzte 90 Tage",
        "Last year":
            "Letztes Jahr",
        "Item name \u2026":
            "Item-Name \u2026",
        "CSV export":
            "CSV-Export",
        "Sum":
            "Summe",
        "Fetching the latest transactions from EVE \u2026":
            "Hole neueste Transaktionen aus EVE \u2026",
        "Update failed: ":
            "Aktualisieren fehlgeschlagen: ",
        " transactions exported: {path}":
            " Transaktionen exportiert: {path}",
        "\u00d8 line":
            "\u00d8-Linie",
        "Character removed. Backup saved: {file}":
            "Charakter entfernt. Backup gesichert: {file}",
        "Character removed.":
            "Charakter entfernt.",
        "Sell order (Jita sell min)":
            "Sell-Order (Jita sell min)",
        "Immediate (Jita buy max)":
            "Sofort (Jita buy max)",
        "Manual (values above)":
            "Manuell (Werte oben)",
        "Calculate from my skills":
            "Aus meinen Skills berechnen",
        "Level ":
            "Level ",
        "Program version":
            "Programm-Version",
        "Accounting (sales tax)":
            "Accounting (Sales Tax)",
        "Broker Relations (broker fee)":
            "Broker Relations (Broker Fee)",
        "\u21bb Fetch from EVE":
            "\u21bb Aus EVE holen",
        "Find the best character automatically":
            "Besten Charakter automatisch finden",
        "Corp standing":
            "Corp-Standing",
        "Faction standing":
            "Fraktions-Standing",
        "Broker fee":
            "Broker Fee",
        "2 years":
            "2 Jahre",
        "1 year":
            "1 Jahr",
        "6 months":
            "6 Monate",
        "Market cache cleared \u2013 {size} freed.":
            "Markt-Cache geleert \u2013 {size} freigegeben.",
        "Reading skills & standings from EVE \u2026":
            "Lese Skills & Standings aus EVE \u2026",
        "Updated ({src}): ":
            "Aktualisiert ({src}): ",
        "Cancelled. Nothing was calculated.":
            "Abgebrochen. Nichts wurde berechnet.",
        "Operation cancelled.":
            "Vorgang abgebrochen.",
        "Gold search \u2026 mode {d}/{n}":
            "Gold-Suche \u2026 Modus {d}/{n}",
        "you are missing {m} of {n} positions":
            "{m} von {n} Positionen fehlen dir",
        "{n} of them the plan builds itself":
            "{n} davon baut der Plan selbst",
        "you already have {n} item(s)":
            "{n} Item(s) hast du bereits",
        "covered":
            "gedeckt",
        "partly":
            "teilweise",
        "missing entirely":
            "fehlt komplett",
        "{c} covered, {p} partly":
            "{c} gedeckt, {p} teilweise",
        "\u21b3 with {who}":
            "\u21b3 bei {who}",
        "Tick all":
            "Alle ankreuzen",
        "None":
            "Keine",
        "Tick only missing":
            "Nur fehlende ankreuzen",
        "{n} {what} copied \u2713":
            "{n} {what} kopiert \u2713",
        " \u2013 {n} skipped without a name":
            " \u2013 {n} ohne Namen ausgelassen",
        "Floor calculation \u00b7 {name}":
            "Boden-Rechnung \u00b7 {name}",
        "Show floor calculation":
            "Boden-Rechnung anzeigen",
        "Freight":
            "Fracht",
        "Searching structures in your open orders \u2026":
            "Suche Strukturen in deinen offenen Orders \u2026",
        "Structure \u201e{name}\u201c saved.":
            "Struktur \u201e{name}\u201c gespeichert.",
        "Structure error (access/scope/ID?): ":
            "Struktur-Fehler (Zugang/Scope/ID?): ",
        "Filter applied (cache, < 5 min old).":
            "Filter angewendet (Cache, < 5 Min alt).",
        "{n} arbitrage hits. ":
            "{n} Arbitrage-Treffer. ",
        "Buy at the source, sell at the destination. Click a column to sort.":
            "Kauf in Quelle, Verkauf im Ziel. Spaltenklick sortiert.",
        "   \u00b7   buy-order price \u2248 {isk} ISK":
            "   \u00b7   Buy-Order-Preis \u2248 {isk} ISK",
        "Turnover balance":
            "Umsatz-Saldo",
        "\u2192 active hub {hub}:  sales tax {tax} %  \u00b7  broker fee {broker} %":
            "\u2192 Aktiver Hub {hub}:  Sales Tax {tax} %  \u00b7  Broker Fee {broker} %",
        "Interface language. Item names always come from EVE and stay English.":
            "Sprache der Oberfl\u00e4che. Item-Namen kommen immer aus EVE und bleiben englisch.",
        "Invention total (all items): ":
            "Invention gesamt (alle Items): ",
        " ({n} in the hangar)":
            " ({n} im Hangar)",
        "  \u00b7  {n} attempts in total \u2192 ":
            "  \u00b7  {n} Versuche gesamt \u2192 ",
        "Invention time includes {pct}% structure rig bonus.":
            "Invention-Zeit enth\u00e4lt {pct}% Struktur-Rig-Bonus.",
        "enough \u2713":
            "genug \u2713",
        "still to build \u00b7 {n} units":
            "noch zu bauen \u00b7 {n} Stk",
        "partly \u2013 {n} still to buy":
            "teilweise \u2013 noch {n} kaufen",
        "{a} / {b} covered":
            "{a} / {b} gedeckt",
        "Also {n} too few: ":
            "Au\u00dferdem {n} zu wenig: ",
        "{n} starts on {cap} slots \u00b7 rounds":
            "{n} Starts auf {cap} Slots \u00b7 Wellen",
        "{n}/{cap} slots":
            "{n}/{cap} Slots",
        "\u2753 could belong to another build plan":
            "\u2753 evtl. anderer Bauplan",
        "Materials":
            "Materialien",
        "Run planner":
            "Runplaner",
        "Own T2 BPC instead of invention":
            "Eigene T2-BPC statt Invention",
        "Ignore cost \u2013 always build":
            "Kosten ignorieren \u2013 immer bauen",
        "Stock counts as already paid":
            "Bestand z\u00e4hlt als bezahlt",
        "On: material taken from your stock costs 0 in this plan - an earlier plan already paid for it. That includes datacores, decryptors and ore. Off: it is valued at what it would cost to replace (the cheaper of buying or building).\n\nChanges only the cost and profit shown. Quantities, the shopping list and build-or-buy stay the same. Saved with each build plan, new plans start with it off; frozen plans keep their numbers.":
            "An: Material aus deinem Bestand kostet in diesem Plan 0 \u2013 ein fr\u00fcherer Plan hat es schon bezahlt. Das gilt auch f\u00fcr Datacores, Decryptoren und Erz. Aus: es wird mit dem bewertet, was der Ersatz kosten w\u00fcrde (kaufen oder bauen, das G\u00fcnstigere).\n\n\u00c4ndert nur die angezeigten Kosten und den Gewinn. Mengen, Einkaufsliste und Bauen/Kaufen bleiben gleich. Wird je Bauplan gespeichert, neue Pl\u00e4ne starten mit aus; eingefrorene Pl\u00e4ne behalten ihre Zahlen.",
        "Subtract assets":
            "Assets abziehen",
        "Load ESI ownership":
            "ESI-Besitz laden",
        "Create shopping list":
            "Einkaufsliste erstellen",
        "Copy blueprint name":
            "Blueprint-Name kopieren",
        "Copy all blueprint names":
            "Alle Blueprint-Namen kopieren",
        "Open in-game market":
            "Im Ingame-Markt \u00f6ffnen",
        "End product":
            "Endprodukt",
        "Redo":
            "Wiederholen",
        # Zwei Volumen-Zeilen im Details-Bereich (emm769)
        'Shopping list volume: {v} m\u00b3':
            'Einkaufsmaterial-Volumen: {v} m\u00b3',
        'End product volume: {v} m\u00b3':
            'Volumen aller Endprodukte: {v} m\u00b3',
        "Volume of the plan's shopping list including the material buffer - "
        'the same number the transport line below uses. This is what has to '
        'come IN.':
            'Volumen der Plan-Einkaufsliste inklusive Materialpuffer \u2013 '
            'dieselbe Zahl wie in der Transportzeile darunter. Das muss '
            'HEREIN.',
        'Packaged volume of ALL end products of this plan - what has to go '
        'OUT once everything is built.':
            'Gepacktes Volumen ALLER Endprodukte dieses Plans \u2013 was '
            'wieder HINAUS muss, wenn alles gebaut ist.',
        "Transport volume (shopping list, incl. buffer):":
            "Transportvolumen (Einkaufsliste, inkl. Puffer):",
        "Manufacturing":
            "Fertigung",
        "All meta":
            "Alle Meta",
        "Tech I (all)":
            "Tech I (gesamt)",
        "Base T1 (meta 0)":
            "Basis-T1 (Meta 0)",
        "Named/Compact (meta 1-4)":
            "Benannt/Compact (Meta 1-4)",
        "All tech levels":
            "Alle Tech-Stufen",
        "All buildable (T1\u2013T3)":
            "Alle baubaren (T1\u2013T3)",
        "{n} days":
            "{n} Tage",
        # (emm1725) die Ringe im Cockpit
        "Since last start":
            "Seit letztem Start",
        "Last start":
            "Letzter Start",
        "{n} sales":
            "{n} Verk\u00e4ufe",
        "No sales yet":
            "Noch keine Verk\u00e4ufe",
        "Last {n} days":
            "Letzte {n} Tage",
        "Best day":
            "Bester Tag",
        "\u00d8 per day":
            "\u00d8 pro Tag",
        "Sales":
            "Verk\u00e4ufe",
        "Days with sales":
            "Tage mit Verkauf",
        "In profit":
            "Im Plus",
        "At a loss":
            "Im Minus",
        "P/L":
            "P/L",
        "Net profit of the sales that came in since you last started MoMa. The fee for changing the price of an order is not in it.":
            "Nettogewinn der Verk\u00e4ufe, die seit dem letzten Start von MoMa dazugekommen sind. Die Geb\u00fchr f\u00fcr Preis\u00e4nderungen an Orders ist nicht drin.",
        "Net profit of the last {n} days, the same number as in Profits. One bar per day, clockwise; the last one is today.":
            "Nettogewinn der letzten {n} Tage, dieselbe Zahl wie in Gewinne. Ein Balken je Tag, im Uhrzeigersinn; der letzte ist heute.",
        "What you would earn or lose if you sold your hangar now. Only items with a known cost and price.":
            "Was du gewinnst oder verlierst, wenn du deinen Hangar jetzt verkaufst. Nur Items mit bekannten Kosten und Preis.",
        "Load recipe data?":
            "Rezeptdaten laden?",
        "For build planning the tool needs EVE's recipe data (about 140 MB, once).":
            "F\u00fcr die Bauplanung braucht das Werkzeug die EVE-Rezeptdaten (rund 140 MB, einmalig).",
        "Without it the Industry tab stays empty. You can load it later at any time with the \u201eLoad SDE\u201c button at the top.":
            "Ohne sie bleibt der Industry-Reiter leer. Du kannst sie jederzeit sp\u00e4ter \u00fcber den Knopf \u201eSDE laden\u201c oben laden.",
        "EVE MoMa setup":
            "EVE MoMa einrichten",
        "Without this data the tool stays empty. It takes a few minutes - you can leave the window open.":
            "Ohne diese Daten bleibt das Werkzeug leer. Es dauert ein paar Minuten \u2013 du kannst das Fenster offen lassen.",
        "Opens your browser. Log in with EVE and confirm the access.":
            "\u00d6ffnet deinen Browser. Melde dich bei EVE an und best\u00e4tige den Zugriff.",
        "Recipe data":
            "Rezeptdaten",
        "About 140 MB, once. Needed for every build plan.":
            "Etwa 140 MB, einmalig. F\u00fcr jeden Bauplan n\u00f6tig.",
        "Price histories":
            "Preisverl\u00e4ufe",
        "For the deal lists. Can also run later in the background.":
            "F\u00fcr die Deal-Listen. Kann auch sp\u00e4ter im Hintergrund laufen.",
        "Quit":
            "Beenden",
        "Closes the program. The setup starts again next time.":
            "Schlie\u00dft das Programm. Die Einrichtung beginnt beim n\u00e4chsten Mal von vorn.",
        "Start":
            "Starten",
        "linked \u2713":
            "verlinkt \u2713",
        "loaded \u2713":
            "geladen \u2713",
        "Waiting for the login in your browser \u2026":
            "Warte auf die Anmeldung im Browser \u2026",
        "Login failed: ":
            "Anmeldung fehlgeschlagen: ",
        "No character linked yet - please try again.":
            "Noch kein Charakter verlinkt \u2013 bitte nochmal.",
        "Downloading \u2026":
            "Lade herunter \u2026",
        "Download failed: ":
            "Download fehlgeschlagen: ",
        "Check your internet connection, then press \u201eTry again\u201c.":
            "Pr\u00fcfe deine Internetverbindung und dr\u00fccke dann \u201eNoch einmal\u201c.",
        "Try again":
            "Noch einmal",
        "Runs in the background once you start.":
            "L\u00e4uft im Hintergrund, sobald du startest.",
        "will run in the background \u2713":
            "l\u00e4uft im Hintergrund \u2713",
        "Everything ready.":
            "Alles bereit.",
        "Meaningful in every mode":
            "Tr\u00e4gt in jedem Modus",
        "Only meaningful in: {modes}":
            "Tr\u00e4gt nur in: {modes}",
        "Which columns are visible - the rest can be switched on.":
            "Welche Spalten sichtbar sind \u2013 der Rest ist zuschaltbar.",
        "Which columns are visible. Default: Build cost/unit, Profit/unit, ISK/h, Runs, Location \u2013 the rest can be switched on.":
            "Welche Spalten sichtbar sind. Standard: Baukosten/Stk, Gewinn/Stk, ISK/Std, Runs \u2013 der Rest ist zuschaltbar.",
        "Excludes all containers from trading \u2013 their contents do not count towards stock, signals or profit.":
            "Schlie\u00dft alle Container vom Handel aus \u2013 ihr Inhalt z\u00e4hlt nicht zu Best\u00e4nden, Signalen und Gewinn.",
        "All five are genuine daytrading (buy cheap via buy order, sell higher via sell order) \u2013 they just hunt for different things:\n\u2022 Spread: the highest realistic profit per day.\n\u2022 Hour trader: items you reliably flip many times per hour (high tradability + margin).\n\u2022 Little competition: hardly any competitors, \u201eset & forget\u201c.\n\u2022 Niche: overlooked mid-sized items with a solid margin.\n\u2022 Capital efficiency: best profit/day per ISK tied up \u2013 ideal when your capital is tight and has to work as hard as possible.":
            "Alle f\u00fcnf sind echtes Daytrading (per Buy-Order billig kaufen, per Sell-Order teurer verkaufen) \u2013 sie jagen nur Unterschiedliches:\n\u2022 Spanne: der h\u00f6chste realistische Gewinn pro Tag.\n\u2022 Stunden-Trader: Items, die du zuverl\u00e4ssig viele Male pro Stunde umschl\u00e4gst (hohe Handelbarkeit + Marge).\n\u2022 Wenig Konkurrenz: kaum Mitbewerber, \u201eset & forget\u201c.\n\u2022 Nische: \u00fcbersehene mittelgro\u00dfe Items mit solider Marge.\n\u2022 Kapitaleffizienz: bester Gewinn/Tag pro gebundenem ISK \u2013 ideal, wenn dein Kapital knapp ist und maximal arbeiten soll.",
        "Only show items of this category (e.g. ships, modules, charges/ammo, drones). Needs the SDE data \u2013 run \u201eLoad SDE\u201c once.":
            "Nur Items dieser Kategorie zeigen (z. B. Schiffe, Module, Ladungen/Munition, Drohnen). Braucht die SDE-Daten \u2013 einmal \u201eSDE laden\u201c.",
        'Purchase price unknown – this item was not bought on the market (loot, self-built, contract) or the purchase predates the transaction import. Hence „—“. Press „Refresh“ at the top: if EVE still lists the purchase, the margin appears.':
            'Kaufpreis unbekannt – dieses Item wurde nicht über den Markt gekauft (Loot, selbst gebaut, Contract) oder der Kauf liegt vor dem Transaktions-Import. Darum „—“. Drück oben „Aktualisieren“: kennt EVE den Kauf noch, erscheint die Marge.',
        "You have both a buy order and a sell order running for this item.":
            "Du hast f\u00fcr dieses Item sowohl eine Kauf- als auch eine Verkaufs-Order laufen.",
        "No purchase price known - cannot be calculated.":
            "Kein Kaufpreis bekannt - kann nicht berechnet werden.",
        "Sell order listed \u2013 waiting for a buyer.":
            "Verkaufs-Order gelistet \u2013 wartet auf einen K\u00e4ufer.",
        "Buy order running \u2013 waiting for someone to sell to you.":
            "Kauf-Order l\u00e4uft \u2013 wartet, dass jemand an dich verkauft.",
        "Filter by meta class: Tech I (standard), Tech II, Tech III, Storyline, Faction, Officer, Deadspace, Abyssal \u2026 Needs the SDE data \u2013 run \u201eLoad blueprints\u201c once. Every item has exactly one meta class.":
            "Nach Meta-Klasse filtern: Tech I (Standard), Tech II, Tech III, Storyline, Faction, Officer, Deadspace, Abyssal \u2026 Braucht die SDE-Daten \u2013 einmal \u201eSDE laden\u201c. Jedes Item hat genau eine Meta-Klasse.",
        "Minimum profit per day = profit/unit \u00d7 daily volume. The most important figure: it catches cheap bulk goods with huge volume just as well as expensive items with small volume. 0 = off.":
            "Mindest-Gewinn pro Tag = Gewinn/Stk \u00d7 Tagesvolumen. Die wichtigste Kennzahl: erfasst billige Massenware mit Riesenvolumen genauso wie teure Items mit kleinem Volumen. 0 = aus.",
        "Flip: buy cheap via buy order, sell higher via sell order (station trading).\nUndervalued: buy from sell orders when below the \u00d8 price of the time window.\nBargain: sudden price crash with a volume spike (someone dumped).\nWorth building: produce and sell at a profit \u2013 the sell price is above the estimated build cost (buildable items only: ships, modules, ammo, drones; no ores/reactions).":
            "Flip: im Buy-Order billig rein, per Sell-Order teurer raus (Station-Trading).\nUnterbewertet: Sell-Order kaufen, wenn unter dem \u00d8-Preis des Zeitfensters.\nSchn\u00e4ppchen: pl\u00f6tzlicher Preis-Crash mit Volumen-Spike (jemand hat gedumpt).\nLohnt sich zu bauen: produzieren und mit Gewinn verkaufen \u2013 Verkaufspreis liegt \u00fcber den gesch\u00e4tzten Baukosten (nur baubare Items: Schiffe, Module, Munition, Drohnen; keine Erze/Reaktionen).",
        "Minimum trade volume per day. Filters out items hardly anyone trades.":
            "Mindest-Handelsvolumen pro Tag. Filtert Items raus, die kaum jemand handelt.",
        "Minimum return on the ISK invested (profit/outlay).":
            "Mindest-Rendite auf das eingesetzte ISK (Gewinn/Einsatz).",
        "Only items up to this sell price (0 = no upper limit).":
            "Nur Items bis zu diesem Sell-Preis (0 = keine Obergrenze).",
        "Optional: how much ISK you want to trade here. Hides markets too thin to absorb your capital (you would move the price yourself otherwise). 0 = no filter.":
            "Optional: Wie viel ISK du hier handeln m\u00f6chtest. Blendet M\u00e4rkte aus, die zu d\u00fcnn sind, um dein Kapital aufzunehmen (du w\u00fcrdest sonst den Preis selbst bewegen). 0 = kein Filter.",
        "Opens the item in the in-game market.":
            "\u00d6ffnet das Item im Ingame-Markt.",
        "All three are holding strategies (buy and wait for recovery):\n\u2022 Below \u00d8: the item trades below its historical average and will probably return there.\n\u2022 Price crash: the item has just dropped sharply \u2013 you bet on the recovery.\n\u2022 Below build cost: the item sells for less than it costs to build \u2013 in the long run the price rises towards production cost. Needs \u201eLoad blueprints\u201c.":
            "Alle drei sind Halte-Strategien (kaufen und auf Erholung warten):\n\u2022 Unter \u00d8: Item handelt unter seinem historischen Durchschnitt und kehrt vermutlich dorthin zur\u00fcck.\n\u2022 Preis-Crash: Item ist gerade stark abgest\u00fcrzt \u2013 du wettest auf die Erholung.\n\u2022 Unter Baupreis: Item wird billiger verkauft, als es zu bauen kostet \u2013 der Preis steigt langfristig Richtung Produktionskosten. Braucht \u201eSDE laden\u201c.",
        "How far below its normal level the item must be at least to count as a buy candidate.":
            "Wie weit das Item mindestens unter seinem Normalniveau liegen muss, um als Kauf-Kandidat zu gelten.",
        "Minimum daily volume \u2013 so you can actually sell the quantity again.":
            "Mindest-Tagesvolumen \u2013 damit du die Menge auch wieder verkauft bekommst.",
        "Target price = normal level the price is expected to recover to (for \u201eBelow build cost\u201c: the build cost). This is where you sell.":
            "Zielpreis = Normalniveau, auf das sich der Preis voraussichtlich erholt (bei \u201eUnter Baupreis\u201c die Baukosten). Hier verkaufst du.",
        "ROUGH estimate until recovery to the target level (discount \u00f7 current upward pace). \u201e?\u201c = only a weak/sideways drift, so especially uncertain. Falling items show \u201e\u2014\u201c (no recovery pace). Just a hint, no guarantee.":
            "GROBE Sch\u00e4tzung bis zur Erholung aufs Zielniveau (Rabatt \u00f7 aktuellem Aufw\u00e4rtstempo). \u201e?\u201c = nur schwacher/seitw\u00e4rts-Drift, also besonders unsicher. Bei fallenden Items steht \u201e\u2014\u201c (kein Erholungstempo). Nur ein Anhaltspunkt, keine Garantie.",
        "Remove individual items completely from the build plan \u2013 copy the names from the game, one item per line. They disappear from the recipe structure, build order and run planner \u2013 automatically, a moment after you stop typing.":
            "Einzelne Items komplett aus dem Bauplan nehmen \u2013 Namen aus dem Spiel kopieren, ein Item pro Zeile. Verschwinden aus Rezept-Struktur, Bau-Reihenfolge und Runplaner \u2013 automatisch, kurz nachdem du aufh\u00f6rst zu tippen.",
        'Ticked = the datacores worked out in the Invention tab are on the shopping list of this plan (Materials tab, „Create shopping list“).':
            'Angehakt = die im Invention-Tab ermittelten Datacores stehen auf der Einkaufsliste dieses Plans (Reiter Materialien, „Einkaufsliste erstellen“).',
        'Ticked = the decryptors worked out in the Invention tab are on the shopping list of this plan (Materials tab, „Create shopping list“) – not with „No decryptor“.':
            'Angehakt = die im Invention-Tab ermittelten Decryptoren stehen auf der Einkaufsliste dieses Plans (Reiter Materialien, „Einkaufsliste erstellen“) – nicht bei „Kein Decryptor“.',
        "Manufacturing time implant (Zainou 'Beancounter' Industry BX-80X). Detected automatically via ESI (button below) or chosen by hand.":
            "Fertigungszeit-Implantat (Zainou 'Beancounter' Industry BX-80X). Per ESI automatisch erkennbar (Button unten) oder manuell w\u00e4hlen.",
        "Fetches the manufacturing/reaction skills of every character from ESI and shows the parallel job slots (for the run planner).":
            "Holt die Fertigungs-/Reaktions-Skills jedes Charakters aus ESI und zeigt die parallelen Job-Slots (f\u00fcr den Runplaner).",
        "Detects automatically which of the plugged-in implants are manufacturing time bonus implants (Zainou 'Beancounter' Industry BX-80X). Needs the implant scope (Settings \u2192 'Implant manufacturing bonus' \u2192 On + relink).":
            "Erkennt automatisch, welche der eingesteckten Implantate ein Fertigungszeit-Bonus-Implantat sind (Zainou 'Beancounter' Industry BX-80X). Braucht den Implantat-Scope (Einstellungen \u2192 'Implantat-Fertigungsbonus' \u2192 An + neu verkn\u00fcpfen).",
        "Recalculates the run planner with the changed character selection.\nThe selection itself is already saved \u2013 the calculation only happens here, so the tool does not recalculate on every click while you change several ticks.":
            "Rechnet den Runplaner mit der ge\u00e4nderten Charakter-Auswahl neu.\nDie Auswahl selbst ist schon gespeichert \u2013 gerechnet wird erst hier, damit das Tool beim Umstellen mehrerer Kreuze nicht bei jedem Klick neu rechnet.",
        "Filter by blueprint name - suggestions appear while typing.":
            "Nach Blueprint-Namen filtern - Vorschl\u00e4ge erscheinen beim Tippen.",
        "Additionally shows (violet) T2 blueprints you CAN build from your T1 blueprints via invention - with cost/profit including the expected invention cost. T2 you already own are not listed twice. Untick both BPO and BPC to see only these.":
            "Zeigt zus\u00e4tzlich (violett) T2-Blueprints, die du aus deinen T1-Blueprints per Invention bauen KANNST - mit Kosten/Gewinn inklusive Invention-Erwartungswert. Schon besessene T2 werden nicht doppelt gelistet. BPO und BPC beide abw\u00e4hlen zeigt nur diese.",
        "What you see":
            "Was du siehst",
        "Click: show only these. Click again: back to before.":
            "Klick: nur diese zeigen. Noch ein Klick: zurück wie vorher.",
        "pick a category to see missing blueprints":
            "wähle eine Kategorie, um fehlende Blueprints zu sehen",
        "{n} you do not own":
            "{n} fehlen",
        "only: {what}":
            "nur: {what}",
        "Your T1 blueprint is here:":
            "Deine T1-Blaupause liegt hier:",
        "Owner: {name}":
            "Besitzer: {name}",
        "Additionally shows (red, at the bottom) blueprints matching the current category/tech selection that you do NOT own - e.g. category \u201eShips\u201c + \u201eTech I\u201c ticked: you see at once which T1 ship blueprints you are still missing. A category must be selected; without one the list would be endless, so it is capped.":
            "Zeigt zus\u00e4tzlich (rot, unten) Blueprints, die zur aktuellen Kategorie/Tech-Auswahl passen, die du aber NICHT besitzt - z.B. Kategorie \u201eSchiffe\u201c + \u201eTech I\u201c angehakt: du siehst sofort, welche T1-Schiffs-Blueprints dir noch fehlen. Eine Kategorie muss ausgew\u00e4hlt sein; ohne sie w\u00e4re die Liste endlos, deshalb ist sie gedeckelt.",
        'Searches your assets and orders for the real EVE structures and assigns them automatically to the build structures on the left – by name, without you having to pick anything.\nOnly after that does „Subtract assets“ in the build plan count the material lying at these structures.\nTakes 10–20 s (ESI). Assigned only on an UNAMBIGUOUS name match – a wrong place would count foreign material as available.':
            'Sucht in deinen Assets und Orders nach den echten EVE-Strukturen und ordnet sie automatisch den Bau-Strukturen links zu – über den Namen, ohne dass du etwas auswählen musst.\nErst danach zählt „Assets abziehen“ im Bauplan das Material, das an diesen Strukturen liegt.\nDauert 10–20 s (ESI). Zugeordnet wird nur bei EINDEUTIGEM Namenstreffer – ein falscher Ort würde fremdes Material als vorhanden zählen.',
        'Link this build structure to its real EVE structure so that „Subtract assets“ only counts material that really lies HERE (not in Jita or elsewhere). The list comes from your known structures – if one is missing, add it with „+“ next to the hub at the top.':
            'Verknüpfe diese Bau-Struktur mit ihrer echten EVE-Struktur, damit „Assets abziehen“ nur das Material zählt, das wirklich HIER liegt (nicht in Jita o.ä.). Die Liste kommt aus deinen bekannten Strukturen – fehlt eine, füge sie oben mit „+“ neben dem Hub hinzu.',
        "RESERVE stock for this plan: its material consumption (purchases + stock coverage + invention) is deducted from the stock of all OTHER build plans \u2013 so plan 2 does not count the purchases of plan 1 as free. The plan itself still sees its stock in full.":
            "Bestand f\u00fcr diesen Plan RESERVIEREN: sein Material-Verbrauch (Einkauf + Bestandsdeckung + Invention) wird bei allen ANDEREN Bauplaenen vom Bestand abgezogen \u2013 damit Plan 2 nicht die Einkaeufe von Plan 1 als frei z\u00e4hlt. Der Plan selbst sieht seinen Bestand weiterhin voll.",
        "rows only: always \u201eNo decryptor\u201c \u2013 My Blueprints calculates the plain invention (ME 2 / TE 4). Choose a decryptor in the build plan (Auto-Decryptor), it can only get better there.":
            "Nur -Zeilen: immer \u201eKein Decryptor\u201c \u2013 Meine Blueprints rechnet die reine Invention (ME 2 / TE 4). Den Decryptor w\u00e4hlst du im Bauplan (Auto-Decryptor), dort kann es nur besser werden.",
        "rows only: the quantity the row is calculated for \u2013 one run. The whole invention cost lands on it, so the build plan with more units can only get cheaper per unit.":
            "Nur -Zeilen: die Menge, f\u00fcr die die Zeile gerechnet ist \u2013 ein Run. Die ganzen Invention-Kosten liegen darauf, der Bauplan mit mehr St\u00fcck wird je St\u00fcck nur billiger.",
        "This plan was marked as completed BY HAND \u2013 regardless of what the ESI finished check counts (e.g. because the invention did not cover every unit).":
            "Dieser Plan wurde MANUELL als abgeschlossen markiert \u2013 unabh\u00e4ngig davon, was der ESI-Fertig-Check z\u00e4hlt (z.B. weil die Invention nicht f\u00fcr alle St\u00fcck gereicht hat).",        "Cannot be estimated \u2013 e.g. no market price for this item.":
            "Nicht sch\u00e4tzbar \u2013 z.B. kein Marktpreis f\u00fcr dieses Item.",
        "Frozen plan: material costs from the frozen state, sale at the last market scan.":
            "Eingefrorener Plan: Materialkosten aus dem Einfrier-Stand, Verkauf zum letzten Markt-Scan.",
        'Tax the OWNER of this structure charges on industry jobs.\nIn game: Show Info on the structure.\nOwn structure usually 0 %, foreign 1-5 %.\nEnters the job cost as EIV × (facility tax + 4 % SCC) - does NOT come from ESI, so it has to be entered here.':
            'Steuer, die der BESITZER dieser Struktur auf Industrie-Jobs erhebt.\nIm Spiel: Show Info auf die Struktur.\nEigene Struktur meist 0 %, fremde 1-5 %.\nGeht als EIV × (Facility-Tax + 4 % SCC) in die Job-Kosten ein - kommt NICHT aus ESI, muss also hier stehen.',
        "Optional: how much ISK you want to collect here. Hides markets too thin to absorb your capital over a holding horizon (you would buy the price up yourself otherwise). 0 = no filter.":
            "Optional: Wie viel ISK du hier einsammeln m\u00f6chtest. Blendet M\u00e4rkte aus, die zu d\u00fcnn sind, um dein Kapital \u00fcber einen Halte-Horizont aufzunehmen (du w\u00fcrdest sonst den Preis selbst hochkaufen). 0 = kein Filter.",
        "Ticks exactly those whose stock does NOT cover the demand (yellow + red) - the usual case.":
            "Kreuzt genau die an, deren Bestand den Bedarf NICHT deckt (gelb + rot) - der \u00fcbliche Fall.",
        "Only items up to this purchase price (0 = no upper limit).":
            "Nur Items bis zu diesem Kaufpreis (0 = keine Obergrenze).",
        'Safety margin on every copied quantity, e.g. 5 %. It also counts in the cost of this plan and in its rows in the Shopping list.':
            'Sicherheitsaufschlag auf jede kopierte Menge, z. B. 5 %. Er zählt auch in den Kosten dieses Plans und in seinen Zeilen im Einkaufswagen.',
        "Copies the list to the clipboard \u2013 paste it into Multibuy in the game to buy straight from sell orders. Only what the PLAN does not cover \u2013 the actual shopping list. If the top says \u201e0 to buy\u201c, there is nothing to copy here (built/covered does not count as missing).":
            "Kopiert die Liste in die Zwischenablage \u2013 im Spiel in Multibuy einf\u00fcgen und direkt aus Sell-Orders kaufen. Nur was der PLAN nicht deckt \u2013 die eigentliche Einkaufsliste. Steht oben \u201e0 zu kaufen\u201c, gibt es hier nichts zu kopieren (gebaut/gedeckt z\u00e4hlt nicht als Fehlmenge).",
        "\u26a0 Suspected dump: the price drop came with MASSIVELY increased volume (\u22652.5x median) - that smells like a real revaluation (patch/meta), not a dip. The old price often does NOT come back then. The rating is already strongly dampened.":
            "\u26a0 Dump-Verdacht: Der Preissturz lief bei MASSIV erh\u00f6htem Volumen (\u22652.5x Median) - das riecht nach echter Neubewertung (Patch/Meta), nicht nach Dip. Der alte Preis kommt dann oft NICHT zur\u00fcck. Wertung ist bereits stark ged\u00e4mpft.",
        "The window's normal price was distorted upwards by a short spike (user case: outlier months ago, decay phase inside the window). The target was secured to the yearly baseline (median of the full history) - the expectation is honest accordingly.":
            "Der Fenster-Normalpreis war durch einen Kurz-Spike nach oben verzerrt (Nutzer-Fall: Ausrei\u00dfer vor Monaten, Abkling-Phase im Fenster). Ziel wurde auf die Jahres-Basislinie (Median der vollen Historie) abgesichert - Erwartung ist entsprechend ehrlich.",
        "S % = sell exit evidence at the DESTINATION: share of the spread the daily highs there reach on average towards the sell order. High = your sell order at the destination is realistically served; low = trading only happens on the buy side \u2013 you would sit on the goods.":
            "S % = Sell-Exit-Beleg am ZIEL: Anteil des Spreads, den die Tages-Hochs dort im Schnitt Richtung Sell-Order erreichen. Hoch = deine Sell-Order am Ziel wird realistisch bedient; niedrig = Handel findet nur an der Buy-Seite statt \u2013 du s\u00e4\u00dfest auf der Ware.",
        "Hardly anything is traded here at the destination \u2013 careful, it may not sell.":
            "Im Ziel wird hier kaum/nichts gehandelt \u2013 Vorsicht, bleibt evtl. liegen.",
        "Copies build plan/swing/manual items (name + quantity) as multibuy for instant purchase from sell orders. Daytrade items are deliberately NOT copied \u2013 they need their own, cheaper buy order instead of buying instantly at the sell price.":
            "Kopiert Bauplan-/Swing-/manuelle Items (Name + Menge) als Multibuy f\u00fcr den Sofortkauf aus Sell-Orders. Daytrade-Items werden bewusst NICHT mitkopiert \u2013 die brauchen eine eigene, g\u00fcnstigere Buy-Order statt sofort zum Sell-Preis zu kaufen.",
        "Sets a realistic quantity for every item shown from your trading list: the share and the days you set above, times what sells per day \u2013 for Regional Trading, what sells at the destination. Items from Swing Trade and Regional Trading never go above what still pays off. Build plan items stay unchanged.":
            "Setzt f\u00fcr jedes angezeigte Item deiner Handelsliste eine realistische Menge: Anteil und Tage, die du oben einstellst, mal Verkauf je Tag \u2013 bei Regional Trading z\u00e4hlt der Verkauf am Ziel. Items aus Swing Trade und Regional Trading gehen nie \u00fcber die Menge, die sich noch lohnt. Bauplan-Items bleiben unver\u00e4ndert.",
        " {n} item(s) limited to what still pays off.":
            " {n} Item(s) auf die Menge begrenzt, die sich noch lohnt.",
        " {n} item(s) set to 1: buying does not pay off right now, or nobody buys them at the destination.":
            " {n} Item(s) auf 1 gesetzt: Der Kauf lohnt sich gerade nicht, oder am Ziel kauft sie niemand.",
        " {n} Regional Trading item(s) unchanged: sales at the destination are unknown.":
            " {n} Item(s) aus Regional Trading unver\u00e4ndert: Der Verkauf am Ziel ist unbekannt.",
        "Nothing changed: only build plan items are shown, and their quantities come from the plan. Choose \u201eStandard trading list\u201c at the top to change that list.":
            "Nichts ge\u00e4ndert: Es sind nur Bauplan-Items zu sehen, und deren Mengen kommen aus dem Plan. W\u00e4hle oben die Standard-Handelsliste, um deren Mengen zu \u00e4ndern.",
        "Suggestion: {units} units  \u2248 {isk}  (the buy orders at the destination take that many)":
            "Vorschlag: {units} St\u00fcck  \u2248 {isk}  (so viele nehmen die Kauf-Orders am Ziel ab)",
        "Sales at the destination \u2248 {v} units/day":
            "Verkauf am Ziel \u2248 {v} St\u00fcck/Tag",
        "On: the \u201eNext\u201c button opens every open shopping item in game one after the other and copies the buy order price. Buying/placing the order is up to you.":
            "An: der \u201eN\u00e4chste\u201c-Knopf \u00f6ffnet der Reihe nach jedes offene Einkaufs-Item ingame und kopiert den Buy-Order-Preis. Kauf/Order setzen machst du selbst.",
        "Opens the next open shopping item in game and copies the buy order price.":
            "\u00d6ffnet das n\u00e4chste offene Einkaufs-Item ingame und kopiert den Buy-Order-Preis.",
        "How much of what the market sells you want to buy. Counts for all items and is also used by \u201eSuggested quantity\u201c. 25 % of 5 days is a little more than one full day of sales. Higher = more at once, but your ISK is tied up longer until everything is sold again.":
            "Wie viel von dem, was der Markt verkauft, du kaufen willst. Gilt f\u00fcr alle Items und auch f\u00fcr \u201eVorgeschlagene Menge\u201c. 25 % von 5 Tagen sind etwas mehr als ein ganzer Tag Verkauf. H\u00f6her = mehr auf einmal, dein ISK ist aber l\u00e4nger gebunden, bis alles wieder verkauft ist.",
        "This item is already in the shopping list. Change the quantity there or remove the item to add it again.":
            "Dieses Item liegt bereits im Einkaufswagen. Menge dort \u00e4ndern oder Item entfernen, um es erneut aufzunehmen.",
        "Buy order price to the clipboard \u2013 paste it into the price field of the buy order in game (outbids the best buy by exactly one valid EVE tick \u2192 you are the top bidder).":
            "Buy-Order-Preis ins Clipboard \u2013 im Spiel ins Preisfeld der Kauf-Order einf\u00fcgen (\u00fcberbietet den besten Buy um genau einen g\u00fcltigen EVE-Tick \u2192 du bist H\u00f6chstbieter).",
        "Click = copy quantity \u00b7 double-click = change quantity":
            "Klick = Menge kopieren \u00b7 Doppelklick = Menge \u00e4ndern",
        "Remove from the shopping list.":
            "Aus der Einkaufsliste entfernen.",
        "Click copies this price \u2013 paste it into the price field of the buy order in game and you are the top bidder.":
            "Klick kopiert diesen Preis \u2013 im Spiel ins Preisfeld der Kauf-Order einf\u00fcgen, dann bist du H\u00f6chstbieter.",
        "Buy instantly, sell via sell order (after tax + broker on the selling side).":
            "Sofort kaufen, per Verkaufs-Order raus (nach Steuer + Broker auf der Verkaufsseite).",
        "Profit in ISK: buy instantly from the sell orders, sell via your own sell order (tax + broker on the selling side). Quantity \u00d7 (net sale \u2212 instant purchase).":
            "Gewinn in ISK: sofort aus den Sell-Orders kaufen, per eigener Verkaufs-Order raus (Steuer + Broker auf der Verkaufsseite). Menge \u00d7 (Netto-Verkauf \u2212 Sofortkauf).",
        "Fetches the current sell prices from the market (Jita) and recalculates the sale price column from them. Without this the list uses the possibly outdated portfolio prices.":
            "Holt die aktuellen Sell-Preise aus dem Markt (Jita) und rechnet die Verkaufspreis-Spalte daraus neu. Ohne das rechnet die Liste mit den evtl. veralteten Portfolio-Preisen.",
        "Copies \u201eitem name sale price\u201c per line in the format EVE's sell window expects. There choose \u201eImport prices from clipboard (Decimal Point)\u201c \u2013 all prices are set at once.":
            "Kopiert \u201eItemname Verkaufspreis\u201c je Zeile im Format, das EVEs Verkaufsfenster erwartet. Dort dann \u201eImport prices from clipboard (Decimal Point)\u201c w\u00e4hlen \u2013 alle Preise werden auf einmal gesetzt.",
        "Clears the display and resets the ticks. \u201eFill from portfolio\u201c fills it again.":
            "Leert die Anzeige und setzt die Haken zur\u00fcck. \u201eAus Portfolio f\u00fcllen\u201c f\u00fcllt sie wieder.",
        "Rebuilds the list from the portfolio: all positions marked SELL there that no longer have an open buy order.\nNeeds no network \u2013 purely from the existing data.":
            "Baut die Liste neu aus dem Portfolio auf: alle Positionen, die dort als VERKAUFEN markiert sind und keine offene Kauf-Order mehr haben.\nBraucht kein Netz \u2013 rein aus den vorhandenen Daten.",
        "Fetches the cheapest sell price at the ACTIVE hub (selectable at the top, player structures included) for every pasted line and puts \u201eitem name price\u201c on the clipboard \u2013 one tick below, so you are at the very top.\nThen in EVE's sell window choose \u201eImport prices from clipboard (Decimal Point)\u201c.":
            "Holt f\u00fcr jede eingef\u00fcgte Zeile den billigsten Sell-Preis am AKTIVEN Hub (oben w\u00e4hlbar, Player-Strukturen inklusive) und legt \u201eItemname Preis\u201c in die Zwischenablage \u2013 einen Tick darunter, damit du ganz oben stehst.\nIn EVE dann im Verkaufsfenster \u201eImport prices from clipboard (Decimal Point)\u201c w\u00e4hlen.",
        "Number of item rows in this list - for a quick cross-check: if you drag more or fewer items into the sell window in game than are listed here, that explains a deviation in the total proceeds without any price being calculated wrongly.":
            "Anzahl Item-Zeilen in dieser Liste - zum schnellen Gegenchecken: ziehst du ingame mehr oder weniger Items ins Verkaufsfenster, als hier aufgef\u00fchrt sind, erkl\u00e4rt das eine Abweichung beim Gesamterl\u00f6s, ohne dass ein Preis falsch berechnet w\u00e4re.",
        "Tick off as done \u2013 strikes the item through.":
            "Als erledigt abhaken \u2013 streicht das Item durch.",
        "Sale price to the clipboard \u2013 paste it into the price field of the sell order in game.":
            "Verkaufspreis ins Clipboard \u2013 im Spiel ins Preisfeld der Verkaufs-Order einf\u00fcgen.",
        "You already have an open sell order for this item at this hub. (Double-click copies the name.)":
            "Du hast f\u00fcr dieses Item an diesem Hub bereits eine offene Sell-Order. (Doppelklick kopiert den Namen.)",
        "Double-click copies the name \u2013 for searching in the inventory.":
            "Doppelklick kopiert den Namen \u2013 zum Suchen im Inventar.",
        "Click copies this price \u2013 paste it into the price field of the sell order (undercuts the best sell by exactly one valid EVE tick).":
            "Klick kopiert diesen Preis \u2013 ins Preisfeld der Verkaufs-Order einf\u00fcgen (unterbietet den besten Sell um genau einen g\u00fcltigen EVE-Tick).",
        "Click copies this price \u2013 it achieves exactly your target margin on the average buy price, regardless of the current market price.":
            "Klick kopiert diesen Preis \u2013 er erzielt genau deine Ziel-Marge auf den \u00d8-Einkaufspreis, unabh\u00e4ngig vom aktuellen Marktpreis.",
        # MARKT STATT ZIEL (Nutzer-Wunsch 22.09.2026): der Markt liegt
        # hoeher als die Ziel-Marge - dann waere der Ziel-Preis geschenkt.
        "MARKET INSTEAD OF TARGET: the cheapest sell at the hub is higher than your target price, so selling at the target price would give away the difference. This price undercuts the market by one tick \u2013 it sells just as fast and earns MORE than your target margin.":
            "MARKT STATT ZIEL: der billigste Sell am Hub liegt H\u00d6HER als dein Ziel-Preis \u2013 zum Ziel-Preis w\u00fcrdest du die Differenz verschenken. Dieser Preis unterbietet den Markt um einen Tick: er verkauft genauso schnell und bringt MEHR als deine Ziel-Marge.",
        "No purchase price known \u2013 profit cannot be calculated.":
            "Kein Einkaufspreis bekannt \u2013 Gewinn nicht berechenbar.",
        "Fetches your open orders and the current market prices and marks where you have been outbid/undercut.\nNote: EVE caches your orders for up to ~20 min \u2013 orders you just changed may still show \u201eoutbid\u201c until the cache refreshes.":
            "Holt deine offenen Orders und die aktuellen Marktpreise und markiert, wo du \u00fcberboten/unterboten wurdest.\nHinweis: EVE cached deine Orders bis ~20 Min \u2013 gerade ge\u00e4nderte zeigen evtl. noch \u201e\u00fcberboten\u201c, bis der Cache auffrischt.",
        "On: the \u201eNext\u201c button opens every order that needs repricing in game one after the other and copies the new price. \u201eModify\u201c/pasting is up to you \u2013 EVE does not allow orders to be changed automatically from outside.":
            "An: der \u201eN\u00e4chste\u201c-Knopf \u00f6ffnet der Reihe nach jede nachzubessernde Order ingame und kopiert den neuen Preis. Das \u201e\u00c4ndern\u201c/Einf\u00fcgen machst du selbst \u2013 EVE erlaubt keine automatische Order-\u00c4nderung von au\u00dfen.",
        "Opens the next order that needs repricing in game and copies the new price.":
            "\u00d6ffnet die n\u00e4chste nachzubessernde Order ingame und kopiert den neuen Preis.",
        "Only check the orders of this character (you change orders per character in game anyway). \u201eOpen\u201c opens the market at this character.":
            "Nur die Orders dieses Charakters pr\u00fcfen (Orders \u00e4nderst du ingame ohnehin pro Charakter). \u201e\u00d6ffnen\u201c \u00f6ffnet den Markt bei diesem Charakter.",
        "How often this order has already been repriced via \u201e\u25b6 Work-through mode\u201c. Every repricing costs a broker fee again (Advanced Broker Relations lowers it but does not make it free) - after many repricings in a row, pushing further is often no longer worth it even if the single-step check above still shows \u201eok\u201c. Right-click a row to undo a misclick.":
            "Wie oft diese Order schon \u00fcber den \u201e\u25b6 Abarbeiten-Modus\u201c nachgebessert wurde. Jede Nachbesserung kostet erneut Broker-Geb\u00fchr (Advanced Broker Relations senkt sie, macht sie aber nicht kostenlos) - bei vielen Nachbesserungen in Folge lohnt sich das Weiterschieben oft nicht mehr, auch wenn der Einzelschritt-Check oben noch \u201eok\u201c zeigt. Rechtsklick auf eine Zeile, um einen Fehlklick r\u00fcckg\u00e4ngig zu machen.",
        "Fetches the latest transactions directly from EVE (bypasses the 30-minute throttle). Note: EVE itself only updates the wallet about once an hour.":
            "Holt die neuesten Transaktionen direkt aus EVE (umgeht die 30-Minuten-Drosselung). Hinweis: EVE selbst aktualisiert das Wallet nur etwa st\u00fcndlich.",
        "Exports the currently filtered transactions as a CSV file \u2013 stores nothing permanently in the app.":
            "Exportiert die aktuell gefilterten Transaktionen als CSV-Datei \u2013 speichert nichts dauerhaft in der App.",
        "Detects plugged-in manufacturing time implants (Zainou 'Beancounter' Industry BX-80X) via ESI and includes their bonus in the build time. Needs a new login (new scope) - visible afterwards under 'Build characters' in the build plan.":
            "Erkennt per ESI eingesteckte Fertigungszeit-Implantate (Zainou 'Beancounter' Industry BX-80X) und rechnet deren Bonus in die Bauzeit ein. Braucht einen erneuten Login (neuer Scope) - danach im Bauplan bei 'Bau-Charaktere' sichtbar.",
        "NET margin (after tax + broker of your order character) IF you reprice to the new price \u2013 i.e. undercut the best sell.":
            "NETTO-Marge (nach Steuer + Broker deines Order-Charakters), WENN du auf den neuen Preis nachbesserst \u2013 also den besten Sell unterbietest.",
        "Copy the new price \u2013 paste it into \u201eModify order\u201c in game.":
            "Neuen Preis kopieren \u2013 ingame in \u201eOrder \u00e4ndern\u201c einf\u00fcgen.",
        "No journal data yet \u2013 run \u201eRefresh\u201c once, then the real fees are collected.":
            "Noch keine Journal-Daten \u2013 einmal \u201eAktualisieren\u201c ausf\u00fchren, dann werden die echten Geb\u00fchren gesammelt.",
        "From this net margin upwards the portfolio marks a position as ready to sell (SELL).":
            "Ab dieser Netto-Marge markiert das Portfolio eine Position als verkaufsbereit (SELL).",
        'Queries the latest release in the GitHub repository and compares it with the running version. Does NOT check the EVE data – the „EVE data“ button at the top right does that.':
            'Fragt die neueste Veröffentlichung im GitHub-Repository ab und vergleicht sie mit der laufenden Fassung. Prüft NICHT die EVE-Daten – das macht der Knopf „EVE-Daten“ oben rechts.',
        "Character whose skills & standings are read.":
            "Charakter, aus dem Skills & Standings gelesen werden.",
        "Reads Accounting, Broker Relations and your standings directly from EVE and fills the fields automatically. Needs the scopes esi-skills + esi-characters \u2013 log in again once if necessary.":
            "Liest Accounting, Broker Relations und deine Standings direkt aus EVE und f\u00fcllt die Felder automatisch. Braucht die Scopes esi-skills + esi-characters \u2013 ggf. einmal neu einloggen.",
        "Reads Accounting + Broker Relations + standings of ALL linked characters from EVE and automatically picks the one with the lowest fees at the active hub (sales tax + broker fee combined) - in case you have several characters and no longer know which one is best skilled for trading.":
            "Liest Accounting + Broker Relations + Standings ALLER verkn\u00fcpften Charaktere aus EVE und \u00fcbernimmt automatisch den, der im aktiven Hub die niedrigsten Geb\u00fchren (Sales Tax + Broker Fee zusammen) ergibt - falls du mehrere Charaktere hast und nicht mehr wei\u00dft, welcher am besten f\u00fcrs Traden geskillt ist.",
        "Your Accounting skill level (0\u20135). Lowers the sales tax by 11 % per level: 7.5 % \u2192 3.375 % at level 5.":
            "Dein Accounting-Skill-Level (0\u20135). Senkt die Sales Tax um 11 % pro Level: 7,5 % \u2192 3,375 % bei Level 5.",
        "Your Broker Relations level (0\u20135). Lowers the broker fee by 0.3 % per level: 3 % \u2192 1.5 % at level 5 (NPC station; the skill has no effect in structures).":
            "Dein Broker-Relations-Level (0\u20135). Senkt die Broker Fee um 0,3 % pro Level: 3 % \u2192 1,5 % bei Level 5 (NPC-Station; in Strukturen wirkt der Skill nicht).",
        "From skills: tax/broker are calculated from your levels + the standings of the active hub, the manual fields are locked. Manual: you enter the percentages above yourself.":
            "Aus Skills: Tax/Broker werden aus deinen Leveln + den Standings des aktiven Hubs berechnet, die manuellen Felder werden gesperrt. Manuell: du gibst die Prozents\u00e4tze oben selbst ein.",
        "Deletes the cached market history and the last hub scan. Reloaded automatically at the next scan \u2013 that next run is slower once. Transactions, characters and shopping list stay.":
            "L\u00f6scht die zwischengespeicherte Markt-Historie und den letzten Hub-Scan. Wird beim n\u00e4chsten Scan automatisch neu geladen \u2013 der n\u00e4chste Lauf ist dann einmalig langsamer. Transaktionen, Charaktere und Einkaufsliste bleiben.",
        "Careful: very old purchases are the cost basis (FIFO) for long-held items. Only delete if you no longer need the profit history of such old trades.":
            "Vorsicht: Sehr alte K\u00e4ufe sind die Kostenbasis (FIFO) f\u00fcr lange gehaltene Items. Nur l\u00f6schen, wenn du die Gewinn-Historie so alter Trades nicht mehr brauchst.",
        "Total assets = wallet + item value + open sell orders + buy order escrow.\nWallet: {balance}\nItem value (net): {value}\nIn sell orders: {sell}\nIn buy orders (escrow): {escrow}":
            "Gesamtverm\u00f6gen = Kontostand + Item-Wert + offene Verkaufs-Orders + Kauf-Order-Escrow.\nKontostand: {balance}\nItem-Wert (netto): {value}\nIn Verkaufs-Orders: {sell}\nIn Kauf-Orders (Escrow): {escrow}",
        "Average margin of the REAL sales in the chosen period: net profit {net} against purchases of {cost} over {trades} trades. ISK-weighted \u2013 big trades count more than small ones.":
            "Durchschnittliche Marge der ECHTEN Verk\u00e4ufe im gew\u00e4hlten Zeitraum: Netto-Gewinn {net} gegen Einkauf {cost} \u00fcber {trades} Trades. ISK-gewichtet \u2013 grosse Trades z\u00e4hlen st\u00e4rker als kleine.",
        'Ticked = I have it (can build). Not ticked = will be bought (no blueprint). The plan recalculates by itself.\nDo I have this blueprint(s)? ':
            'Angehakt = habe ich (kann bauen). Nicht angehakt = wird gekauft (keine Blaupause). Der Plan rechnet von selbst neu.\nHabe ich diese Blaupause(n)? ',
        "{name}\nCLICK the name: set all four roles of this character at once \u2013 and remove them again on the next click.\nParallel job slots from the skills: {slots}\n(Mfg. = manufacturing / Mass Production, React. = reactions / Mass Reactions)":
            "{name}\nKLICK auf den Namen: alle vier Rollen dieses Charakters auf einmal setzen \u2013 und beim n\u00e4chsten Klick wieder entfernen.\nParallele Job-Slots aus den Skills: {slots}\n(Fert. = Fertigung / Mass Production, Reakt. = Reaktionen / Mass Reactions)",
        "Actually paid according to the wallet journal since {since}:\n\u2022 Broker (buy + sell + order changes): {broker}\n\u2022 Sales tax: {tax}\n\n(ESI delivers the journal ~30 days back; the DB collects from introduction on \u2013 older periods are incomplete accordingly.)":
            "Tats\u00e4chlich gezahlt laut Wallet-Journal seit {since}:\n\u2022 Broker (Kauf + Verkauf + Order-\u00c4nderungen): {broker}\n\u2022 Verkaufssteuer: {tax}\n\n(ESI liefert das Journal r\u00fcckwirkend ~30 Tage; die DB sammelt ab Einf\u00fchrung \u2013 \u00e4ltere Zeitr\u00e4ume sind entsprechend unvollst\u00e4ndig.)",
        "Overall progress {pct:.0f} %: {rdone:.0f} of {rall:.0f} planned runs are delivered or running (reactions, components, end product; a running job counts half). {done} of {all} stages have started. ":
            "Gesamtfortschritt {pct:.0f} %: {rdone:.0f} von {rall:.0f} geplanten Runs sind abgeliefert oder laufen (Reaktionen, Komponenten, Endprodukt; ein laufender Job z\u00e4hlt halb). {done} von {all} Stufen sind angelaufen. ",
        "Manufacturing jobs for this product delivered via ESI since the plan was saved: {b} of {q} units.":
            "Seit dem Speichern des Plans per ESI abgelieferte Fertigungs-Jobs f\u00fcr dieses Produkt: {b} von {q} St\u00fcck.",
        " ({n} over plan.)":
            " ({n} \u00fcber Plan.)",
        " \u26a0 CAUTION: several saved plans build this product. The ESI jobs carry no plan assignment, so the same jobs count for EACH of these plans - this bar may be too high.":
            " \u26a0 ACHTUNG: mehrere gespeicherte Pl\u00e4ne bauen dieses Produkt. Die ESI-Jobs tragen keine Plan-Zuordnung, deshalb z\u00e4hlen dieselben Jobs f\u00fcr JEDEN dieser Pl\u00e4ne - dieser Balken kann zu hoch stehen.",
        "Sum over {n} plan(s).":
            "Summe \u00fcber {n} Plan/Pl\u00e4ne.",
        " {n} cannot be estimated and are NOT included.":
            " {n} nicht sch\u00e4tzbar und NICHT enthalten.",
        "Quick estimate with the prices of the last market scan.<br><br>The opened build plan uses real <b>order book prices</b> and therefore usually comes out somewhat <b>more expensive</b> \u2013 a live fetch per material for the whole list would be too slow here.<br>So always open the build plan to compare; this card is for <b>sorting</b>: which plan is worth it at all right now.":
            "Schnellsch\u00e4tzung mit den Preisen des letzten Markt-Scans.<br><br>Der ge\u00f6ffnete Bauplan rechnet mit echten <b>Orderbuch-Preisen</b> und kommt dadurch meist etwas <b>teurer</b> heraus \u2013 hier w\u00e4re ein Live-Abruf je Material f\u00fcr die ganze Liste zu langsam.<br>Zum Vergleichen also immer den Bauplan \u00f6ffnen; die Karte ist zum <b>Sortieren</b> da: welcher Plan lohnt sich gerade \u00fcberhaupt.",
        "Source: {src}. You already have an open buy order for this item in game.":
            "Quelle: {src}. Du hast f\u00fcr dieses Item bereits eine offene Buy-Order ingame.",
        "Sell price from the market scan of: {when}":
            "Sell-Preis aus dem Markt-Scan von: {when}",
        "Tradability: how reliably the item is traded daily on BOTH sides (your buy AND sell order get filled).\n\n":
            "Handelbarkeit: wie zuverl\u00e4ssig das Item t\u00e4glich an BEIDEN Seiten gehandelt wird (deine Buy- UND Sell-Order werden gef\u00fcllt).\n\n",
        "Plan frozen: material costs from the frozen state":
            "Plan eingefroren: Materialkosten aus dem Einfrier-Stand",
        " of {when}":
            " vom {when}",
        ", sale at the last market scan \u2013 the same calculation as in the dialog (\u201epurchase fixed \u00b7 profit live\u201c). At LIVE purchase prices the same card would look different \u2013 but that answers \u201eis a NEW build worth it today?\u201c, not \u201ewhat does MY build yield?\u201c.":
            ", Verkauf zum letzten Markt-Scan \u2013 dieselbe Rechnung wie im Dialog (\u201eEinkauf fest \u00b7 Gewinn live\u201c). Zu LIVE-Einkaufspreisen s\u00e4he dieselbe Karte anders aus \u2013 das beantwortet aber die Frage \u201elohnt ein NEUER Bau heute?\u201c, nicht \u201ewas bringt MEIN Bau?\u201c.",
        "Net margin after tax + broker if you reprice to {price} \u2013 "
        "including the relist fees already paid on this order, spread over "
        "the remaining quantity.":
            "Netto-Marge nach Steuer + Broker, wenn du auf {price} nachbesserst "
            "\u2013 inklusive der Relist-Geb\u00fchren, die auf dieser Order "
            "schon bezahlt sind, verteilt auf die Restmenge.",
        "Bidding up to {price} leaves no flip profit after broker (buy) + tax/broker (sell) \u2013 the market sell is only at {sell}. Better wait than bid up.":
            "H\u00f6herbieten auf {price} l\u00e4sst nach Broker (Kauf) + Steuer/Broker (Verkauf) keinen Flip-Gewinn mehr \u2013 der Markt-Sell liegt nur bei {sell}. Besser warten statt hochbieten.",
        "\u00d8 buy: {avg} + estimated {fee}/unit repricing fees = {adj}.\nRough approximation - fills cannot be matched exactly to individual repricings via ESI.":
            "\u00d8-Kauf: {avg} + gesch\u00e4tzt {fee}/Stk. Nachbesserungs-Geb\u00fchren = {adj}.\nGrobe N\u00e4herung - Fills lassen sich \u00fcber ESI nicht exakt einzelnen Nachbesserungen zuordnen.",
        "You sell at {sell}, \u00d8 buy was {avg} ({pct:+.1f} % after fees and freight). ":
            "Du verkaufst zu {sell}, \u00d8-Kauf war {avg} ({pct:+.1f} % nach Geb\u00fchren und Fracht). ",
        "Profit":
            "Gewinn",
        "Loss or at best break-even":
            "Verlust oder h\u00f6chstens Kostendeckung",
        " on this order.":
            " bei dieser Order.",
        "Sell order price for exactly {pct:.0f}% target margin on {avg} \u00d8 purchase (after tax+broker) - regardless of the current market price.":
            "Sell-Order-Preis f\u00fcr genau {pct:.0f}% Ziel-Marge auf {avg} \u00d8-Einkauf (nach Steuer+Broker) - unabh\u00e4ngig vom aktuellen Marktpreis.",
        "Undercutting to {price} would be BELOW your purchase price (\u00d8 {cost}) after tax + broker \u2013 you would make a loss. Better not reprice.":
            "Unterbieten auf {price} l\u00e4ge nach Steuer + Broker UNTER deinem Einkaufspreis (\u00d8 {cost}) \u2013 du machst dann Verlust. Besser nicht nachbessern.",
        "Inventable from your \u201e{t1}\u201c.\nBuild cost/profit INCLUDING the expected invention cost (datacores, failed attempts, ME 2/TE 4 without decryptor).":
            "Erfindbar aus deinem \u201e{t1}\u201c.\nBaukosten/Gewinn INKLUSIVE Invention-Erwartungswert (Datacores, Fehlversuche, ME 2/TE 4 ohne Decryptor).",
        "Of that, at the linked BUILD structures. Only this quantity is deducted from the demand by the build plan; everything else you have to haul there first (or set the stock scope to \u201e Everywhere\u201c).":
            "Davon an den verkn\u00fcpften BAU-Strukturen. Nur diese Menge zieht der Bauplan vom Bedarf ab; alles andere musst du erst hinkarren (oder den Bestands-Scope auf \u201e \u00dcberall\u201c stellen).",
        "This quantity goes into the shopping list when ticked \u2013 the SHORTFALL, not the full demand.\nFor items already covered (Missing 0) it is the full quantity: ticking there explicitly means \u201ebuy anyway\u201c.":
            "Diese Menge landet beim Ankreuzen im Einkaufswagen \u2013 die FEHLMENGE, nicht der volle Bedarf.\nBei bereits gedeckten Items (Fehlt 0) ist es die volle Menge: ankreuzen hei\u00dft dort ausdr\u00fccklich \u201etrotzdem kaufen\u201c.",
        "Only items whose purchase price is at least this high.":
            "Nur Items, deren Kaufpreis mindestens so hoch ist.",
        "Highlights this window. The full history stays visible dimmed in the background \u2013 so you see the long-term trend on the side.":
            "Hebt dieses Fenster hervor. Die volle Historie bleibt gedimmt im Hintergrund sichtbar \u2013 so siehst du nebenbei den langfristigen Verlauf.",
        "NOTHING of it lies at the build location. You own it, but elsewhere \u2013 the build plan cannot deduct it, you have to bring it there (or set the stock scope to \u201e Everywhere\u201c).":
            "Am Bau-Ort liegt davon NICHTS. Du besitzt es zwar, aber woanders \u2013 der Bauplan kann es nicht abziehen, du musst es hinbringen (oder den Bestands-Scope auf \u201e \u00dcberall\u201c stellen).",
        "It IS there on site, but {n} units are reserved for other build plans":
            "Vor Ort ist es DA, aber {n} Stk sind fuer andere Baupl\u00e4ne reserviert",
        ". This plan must therefore not schedule them. Release the reservation on the other plan's card (the lock button) or finish that plan \u2013 then it is freed automatically.":
            ". Dieser Plan darf sie deshalb nicht einplanen. Reservierung auf der Karte des anderen Plans l\u00f6sen (Schloss-Knopf) oder den Plan abschliessen \u2013 dann wird sie automatisch frei.",
        "MEASURED from comparable earlier dips of this item (not extrapolated).\nExpected swing yield: {isk} ISK/day (profit \u00f7 recovery time) - a shallow fast dip thus beats the deep slow one.":
            "GEMESSEN aus vergleichbaren fr\u00fcheren Dips dieses Items (nicht hochgerechnet).\nErwarteter Swing-Ertrag: {isk} ISK/Tag (Gewinn \u00f7 Erholungsdauer) - flacher schneller Dip schl\u00e4gt damit den tiefen langsamen.",
        "Shopping list is empty \u2013 nothing to copy.":
            "Einkaufswagen ist leer \u2013 nichts zu kopieren.",
        "Mode changed \u2013 \u201eLoad deals\u201c.":
            "Modus gewechselt \u2013 \u201eDeals laden\u201c.",
        "Estimate for {n} of {total} rows: price from the last market scan \u00d7 quantity (+ broker), WITHOUT order depth - with big quantities you buy through several orders and pay more. \u201eLoad prices\u201c fetches the real order book.":
            "Schaetzung fuer {n} von {total} Zeilen: Preis aus dem letzten Markt-Scan \u00d7 Menge (+ Broker), OHNE Order-Tiefe - bei grossen Mengen kaufst du dich durch mehrere Orders und zahlst mehr. \u201ePreise laden\u201c holt das echte Orderbuch.",
        "Calculated from the real order depth of the chosen hub.":
            "Aus der echten Order-Tiefe des gewaehlten Hubs gerechnet.",
        "{rest} of {plan} runs still open. The frozen plan itself stays unchanged.":
            "{rest} von {plan} Runs noch offen. Der eingefrorene Plan selbst bleibt unver\u00e4ndert.",
        "{rest} of {plan} runs still open \u2013 {done} already delivered or currently building (seen via ESI). The frozen plan itself stays unchanged.":
            "{rest} von {plan} Runs noch offen \u2013 {done} bereits abgeliefert oder gerade in Bau (per ESI gesehen). Der eingefrorene Plan selbst bleibt unver\u00e4ndert.",
        "Nothing left to do here \u2013 ESI has this covered. The line stays so you can look up later what was built and what it needed.":
            "Hier ist nichts mehr zu tun \u2013 ESI hat das abgedeckt. Die Zeile bleibt stehen, damit du sp\u00e4ter nachsehen kannst, was gebaut wurde und was es gebraucht hat.",
        "Currently in the build queue according to ESI \u2013 nothing to do here.":
            "Steckt laut ESI gerade in der Bauschleife \u2013 hier ist nichts zu tun.",
        "No job and no stock for this \u2013 the plan does not need these runs any more: every item that would use them is done.":
            "Kein Job und kein Bestand daf\u00fcr \u2013 der Plan braucht diese Runs nicht mehr: alles, was sie verbrauchen w\u00fcrde, ist erledigt.",
        "Nothing to do here \u2013 but there is no delivered job and no stock for it either. Nothing of this was built as far as the tool can tell.":
            "Hier ist nichts zu tun \u2013 es gibt daf\u00fcr aber weder einen abgelieferten Job noch Bestand. Soweit das Werkzeug sehen kann, wurde davon nichts gebaut.",
        "{n} run(s) of it are covered by stock of the product itself (e.g. bought in) \u2013 nothing needs to be built for them.":
            "{n} Run(s) davon deckt der Bestand des Erzeugnisses selbst (z. B. zugekauft) \u2013 daf\u00fcr muss nichts mehr gebaut werden.",
        "finished \u00b7 {n} position(s) completed":
            "fertig \u00b7 {n} Position(en) erledigt",
        "Planned duration of this stage was {d}.":
            "Geplante Dauer dieser Stufe war {d}.",
        "Where stock of yours has already been used for an item, that item is BUILT without comparing prices - even if buying would be cheaper.\n\nThis does not decide WHETHER stock is used; that is what \u201eSubtract assets\u201c does.":
            "Wo f\u00fcr ein Item bereits eigener Bestand eingesetzt wurde, wird dieses Item OHNE Preisvergleich GEBAUT \u2013 auch wenn Kaufen g\u00fcnstiger w\u00e4re.\n\nDies entscheidet NICHT, OB Bestand verwendet wird; das tut \u201eAssets abziehen\u201c.",
        "Without effect while \u201eIgnore costs \u2013 always build\u201c is on: that already builds everything without comparing prices.":
            "Ohne Wirkung, solange \u201eKosten ignorieren \u2013 immer bauen\u201c an ist: das baut ohnehin alles ohne Preisvergleich.",
        "Without effect while \u201eSubtract assets\u201c is off: without stock there is nothing this could act on.":
            "Ohne Wirkung, solange \u201eAssets abziehen\u201c aus ist: ohne Bestand gibt es nichts, worauf es wirken k\u00f6nnte.",
        "What you have to spend NOW: every position on the shopping list at the sell price of the chosen hub.\n\nThis is NOT the same as \u201eMaterial\u201c (which leaves out what comes from your own stock) and not the same as \u201etotal build cost\u201c (which counts that stock at replacement value).":
            "Was du JETZT ausgeben musst: jede Position der Einkaufsliste zum Sell-Preis des gew\u00e4hlten Hubs.\n\nDas ist NICHT dasselbe wie \u201eMaterial\u201c (dort fehlt, was aus deinem eigenen Bestand kommt) und nicht dasselbe wie \u201eBaukosten gesamt\u201c (dort z\u00e4hlt dieser Bestand zu Ersatzkosten mit).",
        "{n} position(s) without a price - they are MISSING from this sum.":
            "{n} Position(en) ohne Preis \u2013 sie FEHLEN in dieser Summe.",
        # emm746: die zweite Haelfte derselben Sperre - es muss noch gar
        # kein Fenster geben, ein laufender Ladevorgang reicht.
        "A build plan is already loading":
            "Ein Bauplan wird gerade geladen",
        "\u201e{name}\u201c is still being calculated. Two plans loading at "
        "the same time would mix their data \u2013 the window that opens "
        "could end up with the other plan's materials.\n\nWait until it is "
        "open, then start the next one.":
            "\u201e{name}\u201c wird noch gerechnet. Zwei Pl\u00e4ne, die "
            "gleichzeitig laden, vermischen ihre Daten \u2013 im Fenster, das "
            "aufgeht, k\u00f6nnten die Materialien des anderen Plans "
            "stehen.\n\nWarte, bis er offen ist, und starte dann den "
            "n\u00e4chsten.",
        "From the blueprint to the finished product. This help shows you every step in the right order.":
            "Von der Blaupause bis zum fertigen Produkt. Diese Hilfe zeigt dir jeden Schritt in der richtigen Reihenfolge.",
        "It guides you tab by tab to the end of the build plan. Amber points are open: click one and MoMa shows you where to set it.":
            "Sie f\u00fchrt dich Tab f\u00fcr Tab bis zum Ende des Bauplans. Amberne Punkte sind offen: klick einen an und MoMa zeigt dir, wo man ihn einstellt.",
        "Follow the checklist":
            "Folge der Checkliste",
        "\u201eKeep it\u201c accepts what is already set. When all points are green, \u201eNext\u201c takes you to the next tab.":
            "\u201ePasst so\u201c \u00fcbernimmt, was schon eingestellt ist. Sind alle Punkte gr\u00fcn, bringt dich \u201eWeiter\u201c zum n\u00e4chsten Tab.",
        "Make every point green":
            "Mach jeden Punkt gr\u00fcn",
        "The shortcut: it sets up the whole plan in one go. You still save, freeze and buy yourself.":
            "Die Abk\u00fcrzung: stellt den ganzen Plan in einem Zug ein. Speichern, einfrieren und einkaufen machst du selbst.",
        "Do you buy ore and refine it yourself? What does hauling cost? Both change your profit.":
            "Kaufst du Erz und verarbeitest es selbst? Was kostet der Transport? Beides \u00e4ndert deinen Gewinn.",
        "Reprocessing and freight":
            "Reprocessing und Fracht",
        "Only for T2. Pick a decryptor in \u201eAuto-Decryptor\u201c \u2013 it also shares the invention jobs out over your characters.":
            "Nur f\u00fcr T2. W\u00e4hle einen Decryptor in \u201eAuto-Decryptor\u201c \u2013 das verteilt auch die Invention-Jobs auf deine Charaktere.",
        "The plan stays as it is until all inventions are delivered. Then it adds what is missing, and the run planner warns you.":
            "Der Plan bleibt, wie er ist, bis alle Inventions abgeliefert sind. Dann erg\u00e4nzt er, was fehlt, und der Runplaner warnt dich.",
        "If inventions fail":
            "Wenn Inventions scheitern",
        "Which blueprints the plan uses and which are missing. \u201eBuy Missing Blueprints\u201c copies the ones you lack.":
            "Welche Blaupausen der Plan nutzt und welche fehlen. \u201eFehlende Blueprints kaufen\u201c kopiert die, die dir fehlen.",
        "Click \u201eCreate shopping list\u201c, then \u201eCopy for Multibuy (sell orders)\u201c and paste it into the Multibuy window in EVE.":
            "Klick auf \u201eEinkaufsliste erstellen\u201c, dann \u201eF\u00fcr Multibuy kopieren (Sell-Orders)\u201c und f\u00fcge sie in EVEs Multibuy-Fenster ein.",
        "Start the jobs from top to bottom. Click a name or a runs button: it is copied and you paste it in EVE.":
            "Starte die Jobs von oben nach unten. Klick auf einen Namen oder Runs-Knopf: er ist kopiert, du f\u00fcgst ihn in EVE ein.",
        "Blue: EVE shows the job as started. Green: it is finished. EVE reports this up to 5 minutes late.":
            "Blau: EVE meldet den Job als gestartet. Gr\u00fcn: er ist fertig. EVE meldet das bis zu 5 Minuten sp\u00e4ter.",
        "Blue and green dots":
            "Blaue und gr\u00fcne Punkte",
        "\u201eDetails\u201c shows where the build cost comes from. Click Build cost or Total profit at the top for the figures per unit.":
            "\u201eDetails\u201c zeigt, woraus die Baukosten bestehen. Klick oben auf Baukosten oder Gewinn gesamt f\u00fcr die Zahlen je St\u00fcck.",
        "Cost and profit":
            "Kosten und Gewinn",
        "Then the plan is finished: click \u201eDone\u201c on its card in \u201eMy build plans\u201c. Open this help again any time with the \u201e?\u201c button.":
            "Dann ist der Plan fertig: klick auf \u201eFertig\u201c auf seiner Karte in \u201eMeine Baupl\u00e4ne\u201c. Diese Hilfe \u00f6ffnest du jederzeit wieder mit dem \u201e?\u201c-Knopf.",
        "Everything delivered?":
            "Alles abgeliefert?",
        "The best deals stand on the right. Right-click an item in the list to put it into the shopping list.":
            "Die besten Deals stehen rechts. Rechtsklick auf ein Item in der Liste legt es in die Einkaufsliste.",
        "Buy a good deal":
            "Einen guten Deal kaufen",
        "Everything you want to buy. \u201eSuggested quantity\u201c fills in how much, \u201eCopy multibuy\u201c copies the list for the game.":
            "Alles, was du kaufen willst. \u201eVorgeschlagene Menge\u201c tr\u00e4gt ein, wie viel, \u201eMultibuy kopieren\u201c kopiert die Liste f\u00fcrs Spiel.",
        "\u201eFill from portfolio\u201c brings in everything marked SELL there, with a sale price for each item.":
            "\u201eAus Portfolio f\u00fcllen\u201c holt alles, was dort mit SELL markiert ist, mit einem Verkaufspreis je Item.",
        "\u201eCheck orders\u201c shows which of your orders were undercut or outbid, and the new price for each.":
            "\u201eOrders pr\u00fcfen\u201c zeigt, welche deiner Orders unterboten oder \u00fcberboten wurden, und den neuen Preis dazu.",
        "Finds what is worth building right now. Right-click an item \u2192 \u201eOpen build plan\u201c.":
            "Findet, was sich gerade zu bauen lohnt. Rechtsklick auf ein Item \u2192 \u201eBauplan \u00f6ffnen\u201c.",
        "\u201eLoad blueprints\u201c fetches YOUR blueprints from EVE. \u201eLoad SDE\u201c at the top loads the recipes for everything.":
            "\u201eBlaupausen laden\u201c holt DEINE Blaupausen aus EVE. \u201eSDE laden\u201c oben l\u00e4dt die Rezepte f\u00fcr alles.",
        "Right-click a blueprint in the scanner or in My blueprints, or click \u201eNew build plan\u201c here.":
            "Rechtsklick auf eine Blaupause im Scanner oder in Meine Blueprints, oder klick hier auf \u201eNeuer Bauplan\u201c.",
        "Add the places you build in, with their rigs. Only then material, time and job cost are right.":
            "Trage die Orte ein, an denen du baust, mit ihren Rigs. Erst dann stimmen Material, Zeit und Jobkosten.",
        "The full tree from the finished item down to ore. The column \u201eAction\u201c says whether you build or buy it.":
            "Der ganze Baum vom fertigen Item bis zum Erz. Die Spalte \u201eAktion\u201c sagt, ob du es baust oder kaufst.",
        "Your saved plans. When everything is delivered, click \u201eDone\u201c and then \u201eSell list\u201c on the card.":
            "Deine gespeicherten Pl\u00e4ne. Ist alles abgeliefert, klick auf der Karte auf \u201eFertig\u201c und dann auf \u201eVerkaufsliste\u201c.",
        "All running jobs of all your characters, and which slots are free.":
            "Alle laufenden Jobs aller deiner Charaktere, und welche Slots frei sind.",
        "Where the material of your build plans is lying: character, hangar and container.":
            "Wo das Material deiner Baupl\u00e4ne liegt: Charakter, Hangar und Container.",
        "The build plan":
            "Der Bauplan",
        "Only one build plan at a time":
            "Nur ein Bauplan gleichzeitig",
        "Two build plans cannot be open at the same time \u2013 they would share their data, and the shopping list of one could end up with the materials of the other.\n\nClose the open plan first, then open the next one.":
            "Es k\u00f6nnen nicht 2 Baupl\u00e4ne gleichzeitig ge\u00f6ffnet sein \u2013 sie w\u00fcrden sich ihre Daten teilen, und die Einkaufsliste des einen k\u00f6nnte die Materialien des anderen enthalten.\n\nSchliesse den offenen Plan zuerst, dann \u00f6ffne den n\u00e4chsten.",
        # Sitzung 17: die 133 Anzeigetexte ueber Variablen (de_scan3)
        "Scan error: ":
            "Scan-Fehler: ",
        "Scanning {hub} \u2026 page {d}/{n}":
            "Scanne {hub} \u2026 Seite {d}/{n}",
        "direct":
            "direkt",
        "fallback table":
            "Fallback-Tabelle",
        " \u00b7 Tech levels ({via}): T1={t1} \u00b7 T2={t2} \u00b7 T3={t3} \u00b7 unknown={t0}":
            " \u00b7 Tech-Stufen ({via}): T1={t1} \u00b7 T2={t2} \u00b7 T3={t3} \u00b7 unbekannt={t0}",
        "Recipes loaded: {m} materials \u00b7 {p} products \u00b7 {pr} invention. \u201eBelow build cost\u201c (swing) & building usable.":
            "Baurezepte geladen: {m} Materialien \u00b7 {p} Produkte \u00b7 {pr} Invention. \u201eUnter Baupreis\u201c (Swing) & Bauen nutzbar.",
        "Flip \u00b7 {sub}":
            "Flip \u00b7 {sub}",
        "{n} implant(s) detected \u2713":
            "{n} Implantat(e) erkannt \u2713",
        "Reaction {v}%":
            "Reakt {v}%",
        "Cost {v}%":
            "Kosten {v}%",
        "Invention \u2212{v}% (job time, included in the Invention tab)":
            "Invention \u2212{v}% (Job-Zeit, im Invention-Tab eingerechnet)",
        "no rig bonuses":
            "keine Rig-Boni",
        " (buildable items in the current scan: T1={t1} \u00b7 T2={t2} \u00b7 T3={t3} \u00b7 unknown={t0} - before the margin/volume filter)":
            " (baubare Items im aktuellen Scan: T1={t1} \u00b7 T2={t2} \u00b7 T3={t3} \u00b7 unbekannt={t0} - vor Marge/Volumen-Filter)",
        "\u2014 (material without price)":
            "\u2014 (Material ohne Preis)",
        "\u2713 top":
            "\u2713 vorne",
        "{ok} of {n} prices copied ({hub}). In EVE: sell window \u2192 \u201eImport prices from clipboard (Decimal Point)\u201c.":
            "{ok} von {n} Preisen kopiert ({hub}). In EVE: Verkaufsfenster \u2192 \u201eImport prices from clipboard (Decimal Point)\u201c.",
        "Contract Median":
            "Contract-Median",
        "Contract":
            "Contract",
        "Recommendation":
            "Empfehlung",
        "Efficiency quantity":
            "Effizienz-Menge",
        "{n} freight trip":
            "{n} Frachtfahrt",
        "{n} freight trips":
            "{n} Frachtfahrten",
        "Shopping list at {which} ({qty}): {vol} m\u00b3 \u00b7 {trips}":
            "Einkaufsliste bei {which} ({qty}): {vol} m\u00b3 \u00b7 {trips}",
        "expensive":
            "teuer",
        "too expensive":
            "zu teuer",
        " \u00b7 short (-{n})":
            " \u00b7 knapp (-{n})",
        # Sitzung 17: Hintergrund-Module, Bauplan-Bestandszeile, CCP-Hinweis
        "No client ID set. Please enter it in the settings.":
            "Keine Client-ID gesetzt. Bitte in den Einstellungen eintragen.",
        "Login cancelled or timed out.":
            "Login abgebrochen oder Zeit\u00fcberschreitung.",
        "State does not match (possible error).":
            "State stimmt nicht \u00fcberein (m\u00f6glicher Fehler).",
        "No token for character {cid}. Link it again.":
            "Kein Token f\u00fcr Charakter {cid}. Neu verkn\u00fcpfen.",
        "403 \u2013 permission missing. Link the character again with \u201eOpen in game\u201c enabled (scope esi-ui.open_window.v1).":
            "403 \u2013 Berechtigung fehlt. Charakter neu verkn\u00fcpfen mit aktiviertem \u201eIngame \u00f6ffnen\u201c (Scope esi-ui.open_window.v1).",
        "{code} \u2013 the character is not logged into the game (or another character is active). {body}":
            "{code} \u2013 Charakter ist nicht im Spiel eingeloggt (oder ein anderer Charakter ist aktiv). {body}",
        "Hub fetch incomplete: {n} of {pages} order book pages could not be loaded (e.g. page {p}) \u2013 the comparison would be distorted, please try again.":
            "Hub-Abruf unvollst\u00e4ndig: {n} von {pages} Orderbuch-Seiten nicht ladbar (z.B. Seite {p}) \u2013 Vergleich w\u00e4re verf\u00e4lscht, bitte erneut versuchen.",
        "No access to the order book of \u201e{name}\u201c with the linked character (check docking/market rights or the token).":
            "Kein Zugriff auf das Orderbuch von \u201e{name}\u201c mit dem verkn\u00fcpften Charakter (Docking-/Markt-Rechte oder Token pr\u00fcfen).",
        "Recipe database download failed: {err}":
            "SDE-Datenbank-Download fehlgeschlagen: {err}",
        "no answer":
            "keine Antwort",
        "only a draft or a pre-release":
            "nur ein Entwurf oder eine Vorabfassung",
        "version tag not readable":
            "Versionsmarke nicht lesbar",
        "Market scan: page 1 of the order book could not be loaded (ESI unreachable?) \u2013 the old snapshot stays active.":
            "Markt-Scan: Seite 1 des Orderbuchs nicht ladbar (ESI nicht erreichbar?) \u2013 alter Snapshot bleibt aktiv.",
        "Market scan incomplete: {n} of {pages} order book pages could not be loaded (e.g. page {p}). The snapshot is NOT saved \u2013 the old one stays active. Please scan again.":
            "Markt-Scan unvollst\u00e4ndig: {n} von {pages} Orderbuch-Seiten nicht ladbar (z.B. Seite {p}). Snapshot wird NICHT gespeichert \u2013 der alte bleibt aktiv. Bitte erneut scannen.",
        "need unknown":
            "Bedarf unbekannt",
        "covered \u2713":
            "gedeckt \u2713",
        "partial \u2013 {n} missing":
            "teilweise \u2013 es fehlen {n}",
        "missing completely \u2013 {n}":
            "fehlt komplett \u2013 {n}",
        "covered \u2713 \u2013 being built":
            "gedeckt \u2713 \u2013 wird gebaut",
        "covered \u2713 \u2013 the plan covers it (stock/jobs)":
            "gedeckt \u2713 \u2013 Plan deckt's (Bestand/Jobs)",
        "{n} finished (still to deliver!)":
            "{n} fertigen (noch abliefern!)",
        "{n} freshly delivered":
            "{n} frisch abgelieferten",
        "{n} RUNNING (pipeline)":
            "{n} LAUFENDEN (Pipeline)",
        "\u2795 {units} units from {jobs} jobs counted in":
            "\u2795 {units} Stk aus {jobs} Jobs mitgerechnet",
        "Stock per ESI \u00b7 as of {m} min ago":
            "Bestand laut ESI \u00b7 Stand vor {m} min",
        "\u26a0 ESI caches assets for up to 1 h \u2013 freshly delivered items may still be missing":
            "\u26a0 ESI cacht Assets bis zu 1 h \u2013 frisch Abgeliefertes fehlt evtl. noch",
        "\u26a0 Not loadable: {what} \u2013 the plan calculates WITHOUT their stock!":
            "\u26a0 Nicht ladbar: {what} \u2013 Plan rechnet OHNE deren Bestand!",
        "Reservations active ({plans}), but none of the local stock is affected":
            "Reservierungen aktiv ({plans}), aber nichts vom hiesigen Bestand betroffen",
        "⚠ Claims exceed the stock on site: {n} units ({t} material type(s)) are promised twice – some plan will run short, buy the gap":
            "⚠ Ansprüche übersteigen den Bestand vor Ort: {n} Einheiten ({t} Materialtyp(en)) sind doppelt versprochen – irgendeinem Plan wird Material fehlen, kaufe die Lücke nach",
        " \u2013 {n} units waiting for delivery":
            " \u2013 {n} Stk warten auf Anlieferung",
        "Once for the whole plan \u2013 NOT per unit:":
            "Einmalig f\u00fcr den ganzen Plan \u2013 NICHT je St\u00fcck:",
        "Frozen: the purchasing stock stays fixed, intermediate products BUILT since then are credited live.":
            "Eingefroren: Einkaufs-Bestand bleibt fix, seither GEBAUTE Zwischenprodukte werden live gutgeschrieben.",
        "Now \u201eLoad deals\u201c.":
            "Jetzt \u201eDeals laden\u201c.",
        "Not a CCP Games product, not endorsed by CCP. The developer has signed the EVE Online Developer License Agreement. EVE Online and all related trademarks belong to CCP hf.":
            "Dieses Werkzeug ist kein Erzeugnis von CCP Games und wird von CCP weder herausgegeben noch unterst\u00fctzt. Der Entwickler hat die EVE Online Developer License Agreement unterzeichnet. EVE Online und alle zugeh\u00f6rigen Marken geh\u00f6ren CCP hf.",
        # Sitzung 17, Block 2: Bauplan-Fenster, Bauplan-Reiter, Optimierer
        "Quantity:":
            "Menge:",
        "Build cost / unit":
            "Baukosten / Stk",
        "Build cost, bundle total":
            "Baukosten, B\u00fcndel gesamt",
        " ISK, bundle total":
            " ISK, B\u00fcndel gesamt",
        "Sell / unit":
            "Sell / Stk",
        "Min. sell price / unit":
            "Min. Verkaufspreis / Stk",
        "{n} blueprint names copied \u2013 one line per blueprint.":
            "{n} Blueprint-Namen kopiert \u2013 eine Zeile je Blueprint.",
        "{ok} recognised, {bad} unknown":
            "{ok} erkannt, {bad} unbekannt",
        "{n} units deducted by reservations ({plans})":
            "{n} Stk durch Reservierungen abgezogen ({plans})",
        "\u26a0 not recognised: ":
            "\u26a0 nicht erkannt: ",
        "Blacklist \u2013 not planned":
            "Blacklist \u2013 nicht eingeplant",
        "on hand":
            "vorhanden",
        "\u2014 nothing to build":
            "\u2014 nichts zu bauen",
        "covered from stock":
            "aus Bestand gedeckt",
        "\u2014 not planned":
            "\u2014 nicht eingeplant",
        "buy":
            "kaufen",
        "buy \u00b7 no recipe":
            "kaufen \u00b7 kein Rezept",
        "buy \u00b7 partly from stock":
            "kaufen \u00b7 teils aus Bestand",
        " ({n} not at the build structure)":
            " ({n} nicht an der Baustruktur)",
        " ({n} location unknown)":
            " ({n} Ort unbekannt)",
        "Never buy and never build these groups:":
            "Diese Gruppen nie kaufen und nie bauen:",
        "(for a build plan)":
            "(f\u00fcr einen Bauplan)",
        "{plan} still needs this material. If you bought it for the build, bring it to your build location instead of selling it.":
            "{plan} braucht dieses Material noch. Hast du es f\u00fcr den Bau gekauft, bring es an deinen Bau-Ort, statt es zu verkaufen.",
        "(order running: {n})":
            "(Order l\u00e4uft: {n})",
        "What is still on order is not taken off this quantity.":
            "Was noch in der Order steht, ist von dieser Menge nicht abgezogen.",
        "(order running)":
            "(Order l\u00e4uft)",
        "this plan builds it":
            "dieser Plan baut es",
        "Largest positions (quantity \u00d7 price):":
            "Gr\u00f6\u00dfte Posten (Menge \u00d7 Preis):",
        "T1 original \u00b7 invention":
            "T1-Original \u00b7 Invention",
        "T1 original for the invention of the T2 copy - it also builds the T1 item that goes into the T2 product.":
            "T1-Original f\u00fcr die Invention der T2-Kopie \u2013 baut au\u00dferdem das T1-Item, das ins T2-Produkt geht.",
        "Copy job: \u2248{d}":
            "Kopierjob: \u2248{d}",
        "Then invention:":
            "Danach Invention:",
        "stock data {n} min old (ESI caches ~1 h)":
            "Bestand {n} Min alt (ESI cacht ~1 h)",
        "reserved by other plans":
            "von anderen Pl\u00e4nen reserviert",
        " + {n} more":
            " + {n} weitere",
        "{n} reserved":
            "{n} reserviert",
        "Hide this number \u2013 for screenshots and streams. Only the display "
        "changes, nothing is calculated differently.":
            "Diese Zahl verdecken \u2013 f\u00fcr Screenshots und Streams. Nur die "
            "Anzeige \u00e4ndert sich, gerechnet wird unver\u00e4ndert.",
        "Show this number again":
            "Diese Zahl wieder zeigen",
        "\u26a0 Market needs a scan!":
            "\u26a0 Markt muss gescannt werden!",
        "\u26a0 Market scan is too old \u2013 please run it again.":
            "\u26a0 Markt-Scan ist zu lange her \u2013 bitte neu laden.",
        "on blacklist \u2013 provided, no blueprint needed":
            "auf der Blacklist \u2013 gestellt, keine Blaupause n\u00f6tig",
        "\u26a0 {n} blacklist line(s) are end products of this plan \u2013 the "
        "blacklist only applies to ingredients, end products are always built: ":
            "\u26a0 {n} Blacklist-Zeile(n) sind Endprodukte dieses Plans \u2013 die "
            "Blacklist gilt nur f\u00fcr Zutaten, Endprodukte werden immer gebaut: ",
        "Invented copy: {runs} runs \u00b7 ME {me} % \u00b7 TE {te} % \u00b7 "
        "needed: {n} copies":
            "Erfundene Kopie: {runs} Runs \u00b7 ME {me} % \u00b7 TE {te} % \u00b7 "
            "ben\u00f6tigt: {n} Kopien",
        "Loading blueprint ownership \u2026 the list is copied right after.":
            "Blaupausen-Besitz wird geladen \u2026 die Liste wird gleich danach kopiert.",
        "Build yourself, per category":
            "Selbst bauen je Kategorie",
        "Plan frozen \u2013 unfreeze it first to change this.":
            "Plan eingefroren \u2013 erst auftauen, um das zu \u00e4ndern.",
        "Click copies the blueprint name:":
            "Klick kopiert den Blaupausen-Namen:",
        "Only {b} original(s) planned - {k} started copy(ies) are left out: "
        "a job on a small copy would not start in game.":
            "Nur {b} Original(e) verplant - {k} angefangene Kopie(n) bleiben "
            "liegen: ein Job auf einer kleinen Kopie wuerde im Spiel nicht "
            "starten.",
        "Copy T1 Blueprint":
            "T1-Blueprint kopieren",
        "{name} copied \u2713":
            "{name} kopiert \u2713",
        " \u2013 you own {n} in total, the rest is not at this plan's structures":
            " \u2013 insgesamt besitzt du {n}, der Rest liegt nicht an den "
            "Strukturen dieses Plans",
        "{n} units are on site as well, but reserved for other build plans":
            "{n} Einheiten liegen ebenfalls vor Ort, sind aber f\u00fcr andere "
            "Baupl\u00e4ne reserviert",
        ". Release the reservation on the other plan's card or finish that plan, "
        "then this plan can use them.":
            ". Gib die Reservierung auf der Karte des anderen Plans frei oder "
            "schliesse ihn ab, dann kann dieser Plan sie nutzen.",
        " \u2013 {n} left out, this plan builds them":
            " \u2013 {n} weggelassen, dieser Plan baut sie",
        " \u2013 {n} unticked, not copied":
            " \u2013 {n} abgew\u00e4hlt, nicht kopiert",
        " {n} position(s) are made by the plan itself.":
            " {n} Position(en) stellt der Plan selbst her.",
        "The build plan makes this item itself - the material for it is already "
        "on the list. Buying it as well would pay for it twice. Tick it only if "
        "you deliberately want to buy it instead.":
            "Der Bauplan stellt dieses Item selbst her \u2013 das Material daf\u00fcr "
            "steht bereits auf der Liste. Es zusätzlich zu kaufen hiesse, zweimal "
            "zu zahlen. Nur ankreuzen, wenn du es bewusst kaufen willst.",
        "No daily volume for any row \u2013 click \u201eLoad prices\u201c here, or "
        "load the Daytrade deals. Without volume there is nothing to suggest.":
            "F\u00fcr keine Zeile ist ein Tagesvolumen bekannt \u2013 hier auf "
            "\u201ePreise laden\u201c klicken oder die Daytrade-Deals laden. Ohne "
            "Volumen gibt es nichts vorzuschlagen.",
        "Everything in this group is taken out of the plan completely \u2013 not "
        "built, not bought, and it disappears from the shopping list and the "
        "run planner. What it would have been made of falls away with it.":
            "Alles aus dieser Gruppe f\u00e4llt komplett aus dem Plan \u2013 wird "
            "weder gebaut noch gekauft und verschwindet aus Einkaufsliste und "
            "Runplaner. Was daf\u00fcr n\u00f6tig w\u00e4re, f\u00e4llt mit weg.",
        "Prefilled from your own blueprint (the worst-researched copy). "
        "Change it and the tool leaves it alone.":
            "Aus deiner eigenen Blaupause vorbelegt (die am schlechtesten "
            "erforschte Kopie). \u00c4nderst du den Wert, fasst das Werkzeug "
            "ihn nicht mehr an.",
        "The cost index is not 0 here but BORROWED from another system \u2013 "
        "{liste}. The number looks plausible, its origin is wrong.":
            "Der Kostenindex ist hier nicht 0, sondern GELIEHEN aus einem "
            "anderen System \u2013 {liste}. Die Zahl sieht plausibel aus, ihre "
            "Herkunft stimmt nicht.",
        "{n} linked character(s) have no role at all \u2013 they build nothing "
        "and their slots do not count.":
            "{n} verkn\u00fcpfte(r) Charakter(e) haben gar keine Rolle \u2013 sie bauen "
            "nichts, und ihre Slots z\u00e4hlen nicht.",
        "Sets all four roles for every linked character. You can untick "
        "individual ones again afterwards.":
            "Setzt alle vier Rollen f\u00fcr jeden verkn\u00fcpften Charakter. Einzelne "
            "kannst du danach wieder abw\u00e4hlen.",
        "BUILD \u00b7 {n} run":
            "BAUEN \u00b7 {n} Run",
        "BUILD \u00b7 {n} runs":
            "BAUEN \u00b7 {n} Runs",
        "\u2697 Reactions \u00b7 stage 1 (\u2192 further reaction)":
            "\u2697 Reaktionen \u00b7 Stufe 1 (\u2192 weitere Reaktion)",
        "\u2697 Reactions \u00b7 stage 2 (\u2192 build)":
            "\u2697 Reaktionen \u00b7 Stufe 2 (\u2192 Bau)",
        "Advanced Components":
            "Advanced Components",
        "Other (fuel blocks, components)":
            "Sonstige (Fuel Blocks, Komponenten)",
        "Material (purchase)":
            "Material (Einkauf)",
        "Freight service ({rate} ISK/m\u00b3)":
            "Frachtdienst ({rate} ISK/m\u00b3)",
        "Job costs":
            "Job-Kosten",
        "Facility tax (owner)":
            "Facility-Tax (Besitzer)",
        "No build cost yet \u2013 wait for the estimate on the card.":
            "Noch keine Baukosten \u2013 warte auf die Sch\u00e4tzung auf der Karte.",
        "only what is stored at the selected hub":
            "nur was am gew\u00e4hlten Hub liegt",
        "Build the end products first, then press \u201eDone\u201c.":
            "Baue zuerst die Endprodukte und dr\u00fccke dann \u201eFertig\u201c.",
        "Could not read all jobs from EVE yet.":
            "EVE hat noch nicht alle Jobs geliefert.",
        "Counting the finished jobs in EVE \u2026":
            "Die fertigen Jobs in EVE werden gez\u00e4hlt \u2026",
        "EVE shows no delivered job for these end products. Deliver them in the game first; EVE reports it a few minutes later.":
            "EVE zeigt keinen abgelieferten Job f\u00fcr diese Endprodukte. Liefere sie zuerst im Spiel ab; EVE meldet es ein paar Minuten sp\u00e4ter.",
        "{n} units built \u2013 they go to the sell list with their build cost as the purchase price. Right-click: forget the build cost of this plan.":
            "{n} St\u00fcck gebaut \u2013 sie kommen mit ihren Baukosten als Einkaufspreis in die Verkaufsliste. Rechtsklick: die Baukosten dieses Plans vergessen.",
        "Note: this plan is not frozen. The build cost per unit is today's estimate.":
            "Hinweis: dieser Plan ist nicht eingefroren. Die Baukosten je St\u00fcck sind die heutige Sch\u00e4tzung.",
        "\n\nThe end products you really built then go to the sell list.":
            "\n\nDie wirklich gebauten Endprodukte kommen dann in die Verkaufsliste.",
        "{q} built units \u2192 sell list \u2713":
            "{q} gebaute St\u00fcck \u2192 Verkaufsliste \u2713",
        "Flies the end products you really built to the sell list. Works after \u201eDone\u201c.":
            "Schickt die wirklich gebauten Endprodukte in die Verkaufsliste. Geht erst nach \u201eFertig\u201c.",
        "Do not count this plan in Profits and Order update":
            "Diesen Plan in Profits und Order update nicht z\u00e4hlen",
        "Count this plan in Profits and Order update again":
            "Diesen Plan in Profits und Order update wieder z\u00e4hlen",
        "This plan counts in Profits and Order update again.":
            "Dieser Plan z\u00e4hlt wieder in Profits und Order update.",
        "No build cost stored for this plan":
            "F\u00fcr diesen Plan sind keine Baukosten gespeichert",
        "This plan no longer counts in Profits and Order update.":
            "Dieser Plan z\u00e4hlt nicht mehr in Profits und Order update.",
        "Fees used on this list: sales tax {tax} %, broker fee {brk} % ({wer}).":
            "Geb\u00fchren dieser Liste: Sales Tax {tax} %, Broker Fee {brk} % ({wer}).",
        "from the settings":
            "aus den Einstellungen",
        "The cost per unit includes the plan's extra cost and own trips.":
            "Die Kosten je St\u00fcck enthalten die Zusatzkosten und die eigenen Fahrten des Plans.",
        "Profit after all fees: {pct} % of the cost ({isk} per unit).":
            "Gewinn nach allen Geb\u00fchren: {pct} % der Kosten ({isk} je St\u00fcck).",
        "ON: every price is set so that {pct} % profit stays in your wallet after all fees \u2013 your target margin from the settings. Every item with a known cost is listed.":
            "AN: jeder Preis ist so gesetzt, dass nach allen Geb\u00fchren {pct} % Gewinn in deiner Wallet bleiben \u2013 deine Ziel-Marge aus den Einstellungen. Gelistet wird jedes Item mit bekannten Kosten.",
        "Where the market is HIGHER than that target price, the row takes the market price instead and is marked in cyan.":
            "Wo der Markt H\u00d6HER liegt als dieser Ziel-Preis, nimmt die Zeile stattdessen den Marktpreis und ist cyan markiert.",
        "OFF: every price is one tick below the cheapest sell order at the hub.":
            "AUS: jeder Preis liegt einen Tick unter der g\u00fcnstigsten Sell-Order am Hub.",
        "Nothing to put on the shopping list \u2013 the plan has nothing missing.":
            "Nichts f\u00fcr den Einkaufswagen \u2013 dem Plan fehlt nichts.",
        "{n} item(s) put on the shopping list as buy orders \u2713":
            "{n} Item(s) als Buy-Orders in den Einkaufswagen gelegt \u2713",
        "{n} item(s) are on the shopping list now.\n\nGo to the shopping list?":
            "{n} Item(s) liegen jetzt im Einkaufswagen.\n\nZum Einkaufswagen wechseln?",
        "How you buy the missing materials - the whole plan is calculated for it.\nSell: you buy right away from the sell orders. Large quantities eat into the order book (market depth); where the orders get more expensive than building, the plan builds.\nBuy: you buy with your own buy orders \u2013 one tick above the best buy order, plus the broker fee. No market depth; build or buy is decided with these prices.\nSwitching recalculates run planner and shopping list as well.":
            "Wie du die fehlenden Materialien kaufst - der ganze Plan wird daf\u00fcr gerechnet.\nSell: du kaufst sofort von den Sell-Orders. Gro\u00dfe Mengen fressen sich ins Orderbuch (Markttiefe); wo die Orders teurer werden als der Eigenbau, baut der Plan.\nBuy: du kaufst \u00fcber eigene Buy-Orders \u2013 ein Tick \u00fcber der besten Buy-Order, plus Broker Fee. Keine Markttiefe; Bauen oder Kaufen wird mit diesen Preisen entschieden.\nUmschalten rechnet auch Run planner und Einkaufsliste neu.",
        "Frozen plan: the purchase is fixed, so there is nothing to switch.":
            "Eingefrorener Plan: der Einkauf steht fest, es gibt nichts umzuschalten.",
        "Now: {mit} of {n} items priced with a buy order, {sell} at the sell price (no buy order at the hub, or it would cost more), {ohne} without any price.\nBroker fee {pct} % ({quelle}). Build cost at sell prices: {alt}; with buy orders: {neu}.":
            "Jetzt: {mit} von {n} Posten mit Buy-Order bewertet, {sell} zum Sell-Preis (keine Buy-Order am Hub, oder sie w\u00e4re teurer), {ohne} ohne jeden Preis.\nBroker Fee {pct} % ({quelle}). Baukosten zu Sell-Preisen: {alt}; mit Buy-Orders: {neu}.",
        "Saved: fees are calculated from your skills. MoMa reads them from EVE now.":
            "Gespeichert: die Geb\u00fchren werden aus deinen Skills berechnet. MoMa liest sie jetzt aus EVE.",
        "ESI: this job is delivered \u2013 run by another character than planned.":
            "ESI: dieser Job ist abgeliefert \u2013 gefahren von einem anderen Charakter als geplant.",
        "{n} of the {m} sold units were built: their cost is the build cost per unit from your build plan, not a purchase.":
            "{n} der {m} verkauften St\u00fcck wurden gebaut: ihr Einstand sind die Baukosten je St\u00fcck aus deinem Bauplan, kein Einkauf.",
        "For this item there is a build plan that was archived without being frozen: its build cost is an estimate.":
            "Zu diesem Item gibt es einen Bauplan, der ohne Einfrieren archiviert wurde: seine Baukosten sind eine Sch\u00e4tzung.",
        "With the roles ticked here, this character may build only {n} of {m} items of this plan. Missing skills: {skills}. (Tools \u2192 Skills shows the details.)":
            "Mit den hier angehakten Rollen darf dieser Charakter nur {n} von {m} Items dieses Plans bauen. Fehlende Skills: {skills}. (Tools \u2192 Skills zeigt die Einzelheiten.)",
        "Own use \u2013 hide from Portfolio":
            "Eigenbedarf \u2013 im Portfolio ausblenden",
        "{name} is hidden from the Portfolio (own use). Bring it back in Settings \u2192 Storage & cleanup.":
            "{name} ist im Portfolio ausgeblendet (Eigenbedarf). Zur\u00fcckholen unter Einstellungen \u2192 Speicher & Aufr\u00e4umen.",
        "Where this item is stored (needs the inventory import). With several places: the one with the most units, \u201e+n\u201c for the others \u2013 the tooltip of the cell lists them all.":
            "Wo dieses Item liegt (braucht den Inventar-Import). Bei mehreren Orten: der mit den meisten St\u00fcck, \u201e+n\u201c f\u00fcr die weiteren \u2013 der Tooltip der Zelle nennt alle.",
        "Own use \u2013 hide from Portfolio ({n})":
            "Eigenbedarf \u2013 im Portfolio ausblenden ({n})",
        "{n} items are hidden from the Portfolio (own use). Bring them back in Settings \u2192 Storage & cleanup.":
            "{n} Items sind im Portfolio ausgeblendet (Eigenbedarf). Zur\u00fcckholen unter Einstellungen \u2192 Speicher & Aufr\u00e4umen.",
        "hidden from the Portfolio \u2713":
            "im Portfolio ausgeblendet \u2713",
        "{n} item(s) are shown in the Portfolio again.":
            "{n} Item(s) stehen wieder im Portfolio.",
        "Own-use items":
            "Eigenbedarf-Items",
        "Own-use items \u2026":
            "Eigenbedarf-Items \u2026",
        "These items are hidden from the Portfolio and the Sell list. Select rows to bring them back. An item that has not been in your inventory for {n} days leaves this list by itself.":
            "Diese Items sind im Portfolio und in der Verkaufsliste ausgeblendet. Zeilen ausw\u00e4hlen, um sie zur\u00fcckzuholen. Ein Item, das {n} Tage lang nicht in deinem Inventar war, verl\u00e4sst diese Liste von selbst.",
        "Hidden since":
            "Ausgeblendet seit",
        "Last seen in inventory":
            "Zuletzt im Inventar",
        "No own-use items. Right-click an item in the Portfolio to hide it.":
            "Keine Eigenbedarf-Items. Rechtsklick auf ein Item im Portfolio blendet es aus.",
        "Show in Portfolio again":
            "Wieder im Portfolio zeigen",
        "Select the items first.":
            "Erst die Items ausw\u00e4hlen.",
        "Items you hid from the Portfolio with \u201eOwn use\u201c. Here you can bring them back. An item that has not been in your inventory for 3 months leaves the list by itself.":
            "Items, die du im Portfolio mit \u201eEigenbedarf\u201c ausgeblendet hast. Hier holst du sie zur\u00fcck. Ein Item, das 3 Monate lang nicht in deinem Inventar war, verl\u00e4sst die Liste von selbst.",
        "Second build of \u201e{name}\u201c is complete (ESI) \u2013 it now counts in Profits.":
            "Zweiter Bau von \u201e{name}\u201c ist fertig (ESI) \u2013 er z\u00e4hlt jetzt in Profits.",
        "Build cost per unit from your build plan ({plan}) \u2013 not a purchase.":
            "Baukosten je St\u00fcck aus deinem Bauplan ({plan}) \u2013 kein Einkauf.",
        "own use":
            "Eigenbedarf",
        "Own use \u2013 not a trade ({n})":
            "Eigenbedarf \u2013 kein Handel ({n})",
        "Count as a trade again ({n})":
            "Wieder als Handel z\u00e4hlen ({n})",
        "Own use \u2013 not counted as a trade: no profit, no portfolio row, no average purchase price. Right-click to count it as a trade again.":
            "Eigenbedarf \u2013 z\u00e4hlt nicht als Handel: kein Gewinn, keine Portfolio-Zeile, kein Durchschnitts-Einkauf. Rechtsklick, um es wieder als Handel zu z\u00e4hlen.",
        "{n} transaction(s) marked as own use \u2013 they no longer count as trades.":
            "{n} Transaktion(en) als Eigenbedarf gekennzeichnet \u2013 sie z\u00e4hlen nicht mehr als Handel.",
        "{n} transaction(s) count as trades again.":
            "{n} Transaktion(en) z\u00e4hlen wieder als Handel.",
        "{n} own use, not counted":
            "{n} Eigenbedarf, nicht gez\u00e4hlt",
        "The seller's own fees are used for the profit: sales tax from the skills, broker fee from the skills and standings at the destination. Without a seller the fees from the settings apply.":
            "F\u00fcr den Gewinn gelten die eigenen Geb\u00fchren des Verk\u00e4ufers: Sales Tax aus den Skills, Broker Fee aus Skills und Standings am Ziel. Ohne Verk\u00e4ufer gelten die Geb\u00fchren aus den Einstellungen.",
        "Fees of {name} applied: sales tax {tax} %, broker fee {broker} %.":
            "Geb\u00fchren von {name} \u00fcbernommen: Sales Tax {tax} %, Broker Fee {broker} %.",
        "Saved: fees are the values you enter by hand.":
            "Gespeichert: es gelten die Geb\u00fchren, die du von Hand eintr\u00e4gst.",
        "Fees updated from EVE ({name}): sales tax {tax} %, broker fee {broker} %.":
            "Geb\u00fchren aus EVE aktualisiert ({name}): Sales Tax {tax} %, Broker Fee {broker} %.",
        "Nothing added \u2013 the shopping list is not empty.":
            "Nichts hinzugef\u00fcgt \u2013 der Einkaufswagen ist nicht leer.",
        "There are already {n} item(s) on the shopping list. Please clear it first \u2013 nothing was added, so you do not buy anything twice.\n\nGo to the shopping list?":
            "Im Einkaufswagen liegen schon {n} Item(s). Bitte leere ihn zuerst \u2013 es wurde nichts hinzugef\u00fcgt, damit du nichts doppelt kaufst.\n\nZum Einkaufswagen wechseln?",
        "The cost comes from the frozen plan \u2013 your purchase is fixed.":
            "Die Kosten stammen aus dem eingefrorenen Plan \u2013 dein Einkauf steht fest.",
        "The plan was not frozen: the cost is the estimate at the market prices of the moment you sent it, not what you paid for the material.":
            "Der Plan war nicht eingefroren: die Kosten sind die Sch\u00e4tzung zu den Marktpreisen im Moment des Schickens, nicht das, was du f\u00fcr das Material bezahlt hast.",
        "You hold {k} more unit(s) of this item that are not part of this row (bought on the market or built elsewhere).":
            "Du h\u00e4ltst {k} weitere St\u00fcck dieses Items, die nicht zu dieser Zeile geh\u00f6ren (am Markt gekauft oder woanders gebaut).",
        "Rows sent from a build plan leave the list too; their build cost stays remembered.":
            "Zeilen aus einem Bauplan gehen ebenfalls aus der Liste; ihre Baukosten bleiben gemerkt.",
        "No item name starts with \u201e{text}\u201c \u2013 showing names that contain it.":
            "Kein Item-Name beginnt mit \u201e{text}\u201c \u2013 gezeigt werden Namen, die es enthalten.",
        "Fixed at {port} for the built-in login. You only choose a port with your own ESI app.":
            "Fest auf {port} f\u00fcr den eingebauten Login. Einen Port w\u00e4hlst du nur mit deiner eigenen ESI-App.",
        "of which facility tax (owner)":
            "davon Facility-Tax (Besitzer)",
        "other structures":
            "weitere Strukturen",
        "no structure assigned":
            "keine Struktur zugewiesen",
        "Tax that the owner of {name} charges on your jobs "
        "there. Part of the job cost and invention rows, not "
        "deducted again.":
            "Steuer, die der Besitzer von {name} auf deine Jobs dort "
            "verlangt. Teil der Zeilen Job-Kosten und Invention, wird "
            "nicht noch einmal abgezogen.",
        "Tax that the owners of the structures charge on "
        "your jobs (job value x their tax rate), summed "
        "over all manufacturing, reaction, copying and "
        "invention jobs of this plan. It is PART of the "
        "job cost and invention rows - shown here, not "
        "deducted again.":
            "Steuer, die die Besitzer der Strukturen auf deine Jobs "
            "verlangen (Job-Wert x ihr Steuersatz), summiert \u00fcber alle "
            "Fertigungs-, Reaktions-, Kopier- und Invention-Jobs dieses "
            "Plans. Sie ist TEIL der Zeilen Job-Kosten und Invention - "
            "hier gezeigt, nicht noch einmal abgezogen.",
        "SCC surcharge":
            "SCC-Abgabe",
        "= Job costs":
            "= Job-Kosten",
        "Plain purchase price of the same quantity: {v}.":
            "Reiner Kaufpreis derselben Menge: {v}.",
        "Blueprints: {name}":
            "Blaupausen: {name}",
        # ---- Corp-Hangar (1.0.8) ----
        "Corporation: {name}": "Corporation: {name}",
        "Corp roles: {name}":
            "Corp-Rollen: {name}",
        "Corp assets: {name}":
            "Corp-Assets: {name}",
        "Corp blueprints: {name}":
            "Corp-Blaupausen: {name}",
        "Corp jobs: {name}":
            "Corp-Jobs: {name}",
        # ---- Corp-Besitz unvollstaendig (emm516) ----
        # emm743: ERSETZT "Corp hangar {name} (no Director role)". Der Satz
        # stand bisher nur dezent da; jetzt zaehlt ein ANGEKREUZTER, aber
        # mangels Rolle unlesbarer Hangar als Luecke im Besitz und muss
        # deshalb sagen, was das fuer den Nutzer bedeutet.
        "Corp hangar {name}: no Director role – blueprints kept there "
        "stay invisible":
            "Corp-Hangar {name}: keine Director-Rolle – Blaupausen, die "
            "dort liegen, bleiben unsichtbar",
        "Corp hangar via {name} (re-link needed)":
            "Corp-Hangar über {name} (neu verlinken)",
        "Corp hangar {name} (no Director role)":
            "Corp-Hangar {name} (keine Director-Rolle)",
        "Corp hangar (no hangar division ticked)":
            "Corp-Hangar (kein Hangar angekreuzt)",
        "Not read: {names} \u2013 only matters if you keep blueprints there.":
            "Nicht gelesen: {names} \u2013 nur wichtig, wenn du dort Blaupausen liegen hast.",
        # ---- Corp-Blaupausen in My Blueprints (1.1.0) ----
        "{corp} · several hangars":
            "{corp} · mehrere Hangars",
        "{corp} · Corp hangar {n}":
            "{corp} · Corp-Hangar {n}",
        "Corp blueprints: no corp hangar selected in the settings":
            "Corp-Blaupausen: in den Einstellungen ist kein Corp-Hangar gewählt",
        "{n} corp blueprint(s) from {corps}":
            "{n} Corp-Blaupause(n) aus {corps}",
        "re-link for corp access: {names}":
            "für Corp-Zugriff neu verlinken: {names}",
        "no Director role in: {corps}":
            "keine Director-Rolle in: {corps}",
        # ---- Vorstufen ohne offenen Verbraucher (1.1.0) ----
        "not needed any more \u2713":
            "nicht mehr n\u00f6tig \u2713",
        "Everything in this plan that uses this item is already built or running - the remaining runs are not needed. Nothing to buy, nothing to start.":
            "Alles in diesem Plan, was dieses Item verbraucht, ist schon gebaut oder l\u00e4uft \u2013 die restlichen Runs braucht es nicht mehr. Nichts zu kaufen, nichts zu starten.",
        "Corp":
            "Corp",
        "Corp: {name}":
            "Corp: {name}",
        "Buy orders are compared against every order whose range reaches this hub \u2013 region-wide orders from other systems included.":
            "Kauf-Orders werden gegen jede Order verglichen, deren Reichweite diesen Hub erreicht \u2013 auch region-weite Orders aus anderen Systemen.",
        "Corp jobs run on the installer's job slots \u2013 they count on that character's card.":
            "Corp-Jobs laufen auf den Job-Slots des startenden Charakters \u2013 sie z\u00e4hlen auf dessen Karte.",
        "{n} corp job(s) \u2013 they run on this character's job slots.":
            "{n} Corp-Job(s) \u2013 sie laufen auf den Job-Slots dieses Charakters.",
        # ---- Einkaufsliste: Gekauftes abziehen (emm980) ----
        "Deduct what I bought":
            "Gekauftes abziehen",
        "When your wallet shows a purchase of an item on this list, the quantity here goes down by what you bought; a fully bought row disappears. Counts only purchases made after the row was added. The wallet does not say what a purchase was for \u2013 buying the same item for something else counts too.":
            "Zeigt dein Wallet einen Kauf eines Items dieser Liste, sinkt die Menge hier um das Gekaufte; eine vollst\u00e4ndig gekaufte Zeile verschwindet. Es z\u00e4hlen nur K\u00e4ufe nach dem Anlegen der Zeile. Das Wallet sagt nicht, wof\u00fcr gekauft wurde \u2013 ein Kauf desselben Items f\u00fcr etwas anderes z\u00e4hlt mit.",
        "{name} done":
            "{name} erledigt",
        "{name} \u2212{n}":
            "{name} \u2212{n}",
        "Bought and deducted: {liste}":
            "Gekauft und abgezogen: {liste}",
        "Shopping list \u2013 bought and deducted: {liste}":
            "Einkaufsliste \u2013 gekauft und abgezogen: {liste}",
        # ---- Ausblenden, Handmenge-Ruecksetzen, Kaufart-Knopf (emm979) ----
        "Hide not worth it":
            "Nicht Lohnende ausblenden",
        "Hides the orders marked red after \u201eCheck prices\u201c (loss, or the fees already eat the profit) \u2013 let those run out. Orders not checked yet stay visible.":
            'Blendet die nach „Preise prüfen“ rot markierten Orders aus (Verlust, oder die Gebühren zehren den Gewinn schon auf) – die lässt du auslaufen. Noch nicht geprüfte Orders bleiben sichtbar.',
        "{n} order(s) hidden \u2013 not worth adjusting.":
            "{n} Order(s) ausgeblendet \u2013 Anpassen lohnt nicht.",
        "Only this one order is worth adjusting.":
            "Nur diese eine Order lohnt das Anpassen.",
        "Source: {src}.":
            "Quelle: {src}.",
        # ---- Favoriten-Mehrfachauswahl, Next + Min profit in der Auslauf-Karte (emm976) ----
        "{n} added to favourites \u2605":
            "{n} zu den Favoriten hinzugef\u00fcgt \u2605",
        "{n} were already in your favourites.":
            "{n} waren schon in deinen Favoriten.",
        "Add {n} items to favourites":
            "{n} Items zu den Favoriten hinzuf\u00fcgen",
        "Goes through the orders that are still worth adjusting, one after another: opens the market in game and copies the new price. Orders marked red are skipped.":
            "Geht nacheinander die Orders durch, bei denen sich das Anpassen noch lohnt: \u00f6ffnet den Markt im Spiel und kopiert den neuen Preis. Rot markierte Orders werden \u00fcbersprungen.",
        "No order here is worth adjusting.":
            "Keine Order hier lohnt das Anpassen.",
        # ---- Portfolio: auslaufende Orders direkt anpassen (emm974) ----
        "Check prices":
            "Preise pr\u00fcfen",
        "Checks every order of this list at ITS place (same check as \u201eOrder update\u201c) \u2013 the hub at the top does not matter. After that every order shows the new price and whether adjusting it is still worth it.":
            'Prüft jede Order dieser Liste an IHREM Ort (dieselbe Prüfung wie „Order-Update“) – der Hub oben spielt keine Rolle. Danach zeigt jede Order den neuen Preis und ob sich das Anpassen noch lohnt.',
        "Checking the prices first \u2026":
            "Pr\u00fcfe zuerst die Preise \u2026",
        "{n} order(s) are at places that are not in your hub list \u2013 add the place with \u201e+\u201c next to the hub box.":
            "{n} Order(s) liegen an Orten, die nicht in deiner Hub-Liste stehen \u2013 f\u00fcge den Ort mit \u201e+\u201c neben der Hub-Box hinzu.",
        "No order to check.":
            "Keine Order zu pr\u00fcfen.",
        "Orders checked at {n} place(s).":
            "Orders an {n} Ort(en) gepr\u00fcft.",
        "Not checked yet: press \u201eCheck orders\u201c.":
            'Noch nicht geprüft: „Orders prüfen“ drücken.',
        "New price":
            "Neuer Preis",
        "You are under-/outbid \u2013 this price puts the order back on top.":
            "Du bist unter- bzw. \u00fcberboten \u2013 mit diesem Preis steht die Order wieder vorn.",
        "Your order is already on top \u2013 one tick better is enough to modify it in game, which restarts its time on the market.":
            "Deine Order steht schon vorn \u2013 ein Tick besser gen\u00fcgt, um sie im Spiel zu \u00e4ndern; damit beginnt ihre Laufzeit neu.",
        "NOT worth it: at this price you make a loss.":
            "Lohnt sich NICHT: zu diesem Preis machst du Verlust.",
        "NOT worth it: the broker fees of earlier changes already eat the profit.":
            "Lohnt sich NICHT: die Broker-Geb\u00fchren fr\u00fcherer \u00c4nderungen zehren den Gewinn schon auf.",
        "Worth it, but below your target margin.":
            "Lohnt sich, liegt aber unter deiner Ziel-Marge.",
        "Worth it.":
            "Lohnt sich.",
        # ---- Einkaufsliste: Kaufart, ehrliche Meldung (emm973) ----
        "Buy instantly (include in multibuy)":
            "Sofort kaufen (in Multibuy aufnehmen)",
        "Buy with a buy order (daytrade, not in multibuy)":
            "Per Buy-Order kaufen (Daytrade, nicht im Multibuy)",
        "{n} row(s) changed \u2713":
            "{n} Zeile(n) ge\u00e4ndert \u2713",
        "Quantities unchanged":
            "Mengen unver\u00e4ndert",
        "{n2} suggestion(s) capped by the order book of {hub} \u2013 buying more there would cost over 8 % above the best price. Switch the hub at the top to where you buy.":
            "{n2} Vorschl\u00e4ge vom Orderbuch von {hub} gedeckelt \u2013 mehr dort zu kaufen w\u00fcrde \u00fcber 8 % \u00fcber dem besten Preis kosten. Stelle den Hub oben auf den Ort, an dem du einkaufst.",
        "The quantities already match the suggestion.":
            "Die Mengen entsprechen schon dem Vorschlag.",
        # ---- Menge von Hand in Verkaufs- und Einkaufsliste (emm972) ----
        "Set by you \u2013 you own {n}.":
            "Von dir gesetzt \u2013 du besitzt {n}.",
        "Change quantity":
            "Menge \u00e4ndern",
        "Change quantity \u2026":
            "Menge \u00e4ndern \u2026",
        "Quantity for {name}:":
            "Menge f\u00fcr {name}:",
        # ---- Rangliste ueber alle Orte, Mengenvorschlag, duenner Markt (emm969) ----
        "Thin market: less than one unit a day is traded here. A high profit per unit helps little if the item sits for weeks.":
            "D\u00fcnner Markt: hier wird weniger als ein St\u00fcck pro Tag gehandelt. Ein hoher Gewinn je St\u00fcck n\u00fctzt wenig, wenn das Item wochenlang liegt.",
        "No profitable trade found. Scan your global hub and the other places with \u201eMarket scan\u201c first.":
            'Kein gewinnbringender Handel gefunden. Scanne zuerst den globalen Hub und die anderen Orte mit „Markt-Scan“.',
        "Sell at":
            "Verkaufen in",
        "Puts every item of this list on the shopping list: buy at your global hub (top bar). Quantity = what trades there in one day; change it in the shopping list.":
            "Legt jedes Item dieser Liste auf die Einkaufsliste: Kauf am globalen Hub (oben). Menge = was dort an einem Tag gehandelt wird; in der Einkaufsliste \u00e4nderbar.",
        "Items traded less than once a day are left out of this ranking, and so are asking prices far above the 90-day average.":
            "Items, die seltener als einmal pro Tag gehandelt werden, fehlen in dieser Rangliste \u2013 ebenso Preise weit \u00fcber dem 90-Tage-Schnitt.",
        "The cheapest sell order here asks {n}\u00d7 the average price of the last 90 days \u2013 nothing sells at that price, so no profit is shown.":
            "Die g\u00fcnstigste Sell-Order hier verlangt das {n}-Fache des 90-Tage-Schnitts \u2013 zu dem Preis verkauft sich nichts, darum steht hier kein Gewinn.",
        "Best trades across all your places":
            "Beste Handelsware \u00fcber alle deine Orte",
        "top items by trade profit per day (buy at your global hub)":
            "Top-Items nach Handelsgewinn pro Tag (Kauf am globalen Hub)",
        "Units traded per day in the region of the \u201eSell in\u201c hub (last {n} days, from stored history).":
            'Stück, die in der Region des „Verkaufen in“-Hubs pro Tag gehandelt werden (letzte {n} Tage, aus der gespeicherten Historie).',
        # ---- Gewinn/Tag, nur Gewinnbringendes, Favoriten-Preise, Doctrine-Auswahl (emm968) ----
        "Only profitable to trade":
            "Nur was Handelsgewinn bringt",
        "Shows only items with a positive trade profit: buy at your global hub (top bar), sell at that place. The list of the global hub itself stays complete.":
            "Zeigt nur Items mit positivem Handelsgewinn: am globalen Hub (oben) kaufen, an diesem Ort verkaufen. Die Liste des globalen Hubs selbst bleibt vollst\u00e4ndig.",
        "Trade profit/day":
            "Handelsgewinn/Tag",
        "Trade profit per unit \u00d7 units traded per day here. The upper limit if ALL of that trade were yours.":
            "Handelsgewinn je St\u00fcck \u00d7 St\u00fcck, die hier pro Tag gehandelt werden. Die Obergrenze, wenn der GANZE Handel dort deiner w\u00e4re.",
        "No price: scan the hub with \u201eMarket scan\u201c first.":
            'Kein Preis: den Hub erst mit „Markt-Scan“ scannen.',
        "Buy at {kauf}, sell at {verkauf} (\u201eSell in\u201c of Regional Trading). Prices from the last market scan of each hub; profit after tax, broker and freight.":
            'Kauf bei {kauf}, Verkauf bei {verkauf} („Verkaufen in“ von Regional Trading). Preise aus dem letzten Markt-Scan des jeweiligen Hubs; Gewinn nach Steuer, Broker und Fracht.',
        "Tick only what is cheaper at Jita (all ships)":
            "Nur anhaken, was in Jita g\u00fcnstiger ist (alle Schiffe)",
        "Tick only what is worth building (all ships)":
            "Nur anhaken, was sich zu bauen lohnt (alle Schiffe)",
        # ---- Market stats: Handelsgewinn gegen den globalen Hub (emm967) ----
        "Trade profit/unit":
            "Handelsgewinn/Stk",
        "Profitable items \u2192 shopping list":
            "Gewinnbringende Items \u2192 Einkaufsliste",
        "Trade profit per unit: buy at {hub} for {buy}{fracht}, sell here for {sell} ({net} after tax and broker).":
            "Handelsgewinn je St\u00fcck: bei {hub} f\u00fcr {buy}{fracht} kaufen, hier f\u00fcr {sell} verkaufen ({net} nach Steuer und Broker).",
        "freight":
            "Fracht",
        "(no freight counted)":
            "(ohne Fracht gerechnet)",
        "Puts every item of this list with a POSITIVE trade profit on the shopping list: buy at your global hub (top bar), sell here. Quantity = what trades here in one day; change it in the shopping list.":
            "Legt jedes Item dieser Liste mit POSITIVEM Handelsgewinn auf die Einkaufsliste: am globalen Hub (oben) kaufen, hier verkaufen. Menge = was hier an einem Tag gehandelt wird; in der Einkaufsliste \u00e4nderbar.",
        "Nothing here makes a trade profit against your global hub right now.":
            "Hier bringt gerade nichts einen Handelsgewinn gegen\u00fcber deinem globalen Hub.",
        # ---- Doctrines: Auswahl-Helfer + Einkaufswagen (emm966) ----
        "Tick only what is cheaper at Jita":
            "Nur anhaken, was in Jita g\u00fcnstiger ist",
        "Tick only what is worth building":
            "Nur anhaken, was sich zu bauen lohnt",
        "Missing \u2192 shopping list":
            "Fehlendes \u2192 Einkaufsliste",
        "Missing \u2192 shopping list (all ships)":
            "Fehlendes \u2192 Einkaufsliste (alle Schiffe)",
        "Ticks only the positions that are cheaper to buy at Jita than at this trade hub (the column \u201echeaper at\u201c, freight included when you set a rate) and unticks the rest. Sales tax and broker fee are not in this comparison \u2013 for a profit use \u201eTick only what earns money\u201c.":
            "Hakt nur die Positionen an, die in Jita g\u00fcnstiger zu kaufen sind als an diesem Handels-Hub (Spalte \u201eg\u00fcnstiger bei\u201c, mit Fracht, wenn du einen Satz gesetzt hast), und nimmt beim Rest den Haken weg. Verkaufssteuer und Broker-Geb\u00fchr sind in diesem Vergleich nicht drin \u2013 f\u00fcr Gewinn nimm \u201eNur anhaken, was Geld bringt\u201c.",
        "For filling up the hub: ticks only what you can buy at Jita, haul here and sell with a profit after freight, sales tax and broker fee, and what sells at least one unit a day here. Selling price: the cheapest offer here, never above your \u201eBuyable up to\u201c limit. For complete ships (contracts) use \u201eBuild complete ships\u201c, it ignores the ticks.":
            "Zum Auff\u00fcllen des Hubs: hakt nur an, was du in Jita kaufen, herbringen und nach Fracht, Verkaufssteuer und Broker-Geb\u00fchr mit Gewinn verkaufen kannst und wovon hier mindestens ein Stück am Tag verkauft wird. Verkaufspreis: das g\u00fcnstigste Angebot hier, nie \u00fcber deiner Grenze \u201eKaufbar bis\u201c. F\u00fcr ganze Schiffe (Contracts) nimm \u201eGanze Schiffe bauen\u201c, dort z\u00e4hlen die Haken nicht.",
        "Tick only what earns money": "Nur anhaken, was Geld bringt",
        "Tick only what earns money (all ships)":
            "Nur anhaken, was Geld bringt (alle Schiffe)",
        "Tick all (all ships)": "Alles anhaken (alle Schiffe)",
        "If everything missing sells: +{isk} ISK.":
            "Wenn sich alles Fehlende verkauft: +{isk} ISK.",
        "Ticks only the positions whose build cost is below the Jita price (delivered, when you set a freight rate) and unticks the rest. Items without a recipe or without a price stay unticked.":
            "Hakt nur die Positionen an, deren Baukosten unter dem Jita-Preis liegen (frei Haus, wenn du einen Frachtsatz gesetzt hast), und nimmt beim Rest den Haken weg. Items ohne Rezept oder ohne Preis bleiben ohne Haken.",
        "Puts every ticked position that is missing on the shopping list, with the missing quantity. Items already on the list stay as they are.":
            "Legt jede angehakte Position, die fehlt, mit der fehlenden Menge auf die Einkaufsliste. Was schon auf der Liste steht, bleibt unver\u00e4ndert.",
        "Puts everything ticked and missing across ALL ships of this doctrine on the shopping list - the same item on several ships is added up.":
            "Legt alles, was angehakt ist und fehlt, \u00fcber ALLE Schiffe dieser Doctrine auf die Einkaufsliste \u2013 dasselbe Item auf mehreren Schiffen wird addiert.",
        "Press \u201eFetch market\u201c first \u2013 without prices there is nothing to compare.":
            'Erst „Markt abrufen“ drücken – ohne Preise gibt es nichts zu vergleichen.',
        "Set a freight rate first (sell list or Regional Trading) – without it Jita and this hub cannot be compared.":
            "Erst einen Frachtsatz setzen (Verkaufsliste oder Regional Trading) – ohne ihn lassen sich Jita und dieser Hub nicht vergleichen.",
        "{n} of {m} position(s) ticked.":
            "{n} von {m} Position(en) angehakt.",
        "{n} were already on the list.":
            "{n} standen schon auf der Liste.",
        "{n} item(s) put on the shopping list.":
            "{n} Item(s) auf die Einkaufsliste gelegt.",
        # ---- Doctrines: Knoepfe fuer alle Schiffe (emm965) ----
        "All ships of this doctrine:":
            "Alle Schiffe dieser Doctrine:",
        "Multi build plan (all ships)":
            "Multi-Bauplan (alle Schiffe)",
        "Copy missing (all ships, multibuy)":
            "Fehlendes kopieren (alle Schiffe, Multibuy)",
        "One multi build plan for everything ticked and missing across ALL ships of this doctrine.":
            "Ein Multi-Bauplan für alles, was angehakt ist und fehlt – über ALLE Schiffe dieser Doctrine.",
        "Copies everything ticked and missing across ALL ships of this doctrine as Name<TAB>quantity - the same item on several ships is added up. Paste straight into EVE's multibuy.":
            "Kopiert alles, was angehakt ist und fehlt, über ALLE Schiffe dieser Doctrine als Name<TAB>Menge – dasselbe Item auf mehreren Schiffen wird addiert. Direkt in EVEs Multibuy einfügen.",
        # ---- Favoriten-Items im Einkaufswagen (emm962) ----
        "Favourites ({n})":
            "Favoriten ({n})",
        "Hub switched \u2013 press \u201eCheck orders\u201c to see your orders there.":
            "Hub gewechselt \u2013 dr\u00fccke \u201eOrders pr\u00fcfen\u201c, um deine Orders dort zu sehen.",
        "Hub switched":
            "Hub gewechselt",
        "Your orders are not loaded yet":
            "Deine Orders sind noch nicht geladen",
        "Press \u201eCheck orders\u201c at the top":
            "Dr\u00fccke oben \u201eOrders pr\u00fcfen\u201c",
        "Remove all favourites?":
            "Alle Favoriten entfernen?",
        "Favourites":
            "Favoriten",
        "Your lasting list with the same buttons. Right-click any item in MoMa \u2192 \u201eAdd to favourites\u201c. What you buy is not taken off here.":
            "Deine feste Liste mit denselben Kn\u00f6pfen. Rechtsklick auf ein Item in MoMa \u2192 \u201eZu Favoriten hinzuf\u00fcgen\u201c. Gekauftes wird hier nicht abgezogen.",
        "Add to favourites":
            "Zu Favoriten hinzuf\u00fcgen",
        "Remove from favourites":
            "Aus Favoriten entfernen",
        "Selected \u2192 shopping list":
            "Auswahl \u2192 Einkaufswagen",
        "All favourites \u2192 shopping list":
            "Alle Favoriten \u2192 Einkaufswagen",
        "No favourites yet. Right-click an item and choose \u201eAdd to favourites\u201c.":
            "Noch keine Favoriten. Rechtsklick auf ein Item und \u201eZu Favoriten hinzuf\u00fcgen\u201c w\u00e4hlen.",
        "Select one or more favourites first.":
            "Erst einen oder mehrere Favoriten markieren.",
        "{n} added to the shopping list \u2713":
            "{n} auf die Einkaufsliste gelegt \u2713",
        "{n} favourite(s) added to the shopping list, {k} were already on it.":
            "{n} Favorit(en) auf die Einkaufsliste gelegt, {k} standen schon drauf.",
        "added to favourites \u2605":
            "zu den Favoriten hinzugef\u00fcgt \u2605",
        "already in your favourites":
            "steht schon in deinen Favoriten",
        # ---- Mindestvolumen-Pauschale des Frachtdienstes (emm961) ----
        "Freight minimum:":
            "Mindestfracht:",
        "\u2212 Freight minimum":
            "\u2212 Mindestfracht",
        "Surcharge up to the flat fee of your freight service: a route whose volume stays under the minimum volume costs the flat fee instead of ISK/m\u00b3. With Multi-Hub it is calculated per hub.":
            "Zuschlag bis zur Pauschale deines Frachtdienstes: eine Strecke, deren Volumen unter dem Mindestvolumen bleibt, kostet die Pauschale statt ISK/m\u00b3. Mit Multi-Hub wird je Hub gerechnet.",
        "Minimum volume of your freight service. A route that carries less than this costs the flat fee next to it instead of ISK/m\u00b3. 0 = no minimum.\nWith Multi-Hub the plan checks every hub on its own and leaves out a hub whose small share would cost more in flat fee than buying there saves.":
            "Mindestvolumen deines Frachtdienstes. Eine Strecke mit weniger Volumen kostet die Pauschale daneben statt ISK/m\u00b3. 0 = kein Mindestvolumen.\nMit Multi-Hub pr\u00fcft der Plan jeden Hub einzeln und l\u00e4sst einen Hub weg, dessen kleiner Anteil mehr Pauschale kosten w\u00fcrde, als der Kauf dort spart.",
        "Flat fee of your freight service for a route under the minimum volume, e.g. 20M. 0 = no minimum.\nOnly routes with a freight rate (ISK/m\u00b3) are charged \u2013 a hub at the build site has no freight and no flat fee.":
            "Pauschale deines Frachtdienstes f\u00fcr eine Strecke unter dem Mindestvolumen, z. B. 20M. 0 = kein Mindestvolumen.\nBerechnet wird nur bei Strecken mit Frachtsatz (ISK/m\u00b3) \u2013 ein Hub am Bau-Ort hat keine Fracht und keine Pauschale.",
        "{hub}: skipped \u2013 below the freight minimum (the flat fee would cost more than buying there saves)":
            "{hub}: ausgelassen \u2013 unter dem Mindestvolumen (die Pauschale w\u00fcrde mehr kosten, als der Kauf dort spart)",
        # ---- Meine Bauplaene: Zeile "ARCHIVE (n)" (emm959) ----
        "ARCHIVE ({n})":
            "ARCHIV ({n})",
        "Archived build plans - click to see them and bring them back.":
            "Archivierte Baupl\u00e4ne - Klick zeigt sie und holt sie zur\u00fcck.",
        # ---- Einkaufsliste: von Hand hinzufuegen (emm957) ----
        "Add any item: type its name \u2026":
            "Beliebiges Item hinzuf\u00fcgen: Namen tippen \u2026",
        "already on the shopping list":
            "steht schon auf der Einkaufsliste",
        "{name} is already on the shopping list \u2013 change the quantity there.":
            "{name} steht schon auf der Einkaufsliste \u2013 \u00e4ndere die Menge dort.",
        # ---- Bauzeit in der Rezeptstruktur (emm955) ----
        "Build time: {tot} (as set in the Run planner)":
            "Bauzeit: {tot} (wie im Runplaner eingestellt)",
        "The same total time the Run planner shows - for the characters and slots ticked there. Change them in the Run planner and this line follows.":
            "Dieselbe Gesamtzeit, die der Runplaner zeigt - f\u00fcr die dort angehakten Charaktere und Slots. \u00c4nderst du sie im Runplaner, zieht diese Zeile nach.",
        # ---- Kauf-Enden im Buendel + ganze Schiffe (emm951) ----
        "Buy end products that are cheaper to buy":
            "Endprodukte kaufen, wenn Kaufen billiger ist",
        "On: an end product of this bundle is bought instead of built when buying it at the plan's hub costs less than building it. It then stands in the shopping list and gets no job. Without a sell order at the hub there is no comparison - it is built. Off (default): every end product is built.":
            "An: ein Endprodukt dieses Bündels wird gekauft statt gebaut, wenn der Kauf am Hub des Plans weniger kostet als der Bau. Es steht dann in der Einkaufsliste und bekommt keinen Job. Ohne Sell-Order am Hub gibt es keinen Vergleich - es wird gebaut. Aus (Vorgabe): jedes Endprodukt wird gebaut.",
        "Buy faction end products":
            "Faction-Endprodukte kaufen",
        "On: faction end products are bought, not built from LP blueprints. Off (default): they are built like every other end product.":
            "An: Faction-Endprodukte werden gekauft, nicht aus LP-Blaupausen gebaut. Aus (Vorgabe): sie werden gebaut wie jedes andere Endprodukt.",
        "Plan frozen – unfreeze it first to change this.":
            "Plan eingefroren – erst auftauen, um das zu ändern.",
        "bought":
            "gekauft",
        "This end product is bought, not built - it stands in the shopping list and needs no blueprint and no job.":
            "Dieses Endprodukt wird gekauft, nicht gebaut - es steht in der Einkaufsliste und braucht weder Blaupause noch Job.",
        "Build complete ships (ignore market)":
            "Ganze Schiffe bauen (Markt ignorieren)",
        "Off: only what is missing on the market of your trade hub. On: every ticked item with the full quantity for all ships - what is already on the market there is ignored.":
            "Aus: nur was am Markt deines Trade-Hubs fehlt. An: jedes angehakte Item mit der vollen Menge für alle Schiffe - was dort schon am Markt liegt, wird ignoriert.",
        "cost (missing)":
            "Kosten (fehlend)",
        # ---- Archiv von Hand (emm949) ----
        "Archive ({n})":
            "Archiv ({n})",
        "Archive":
            "Archivieren",
        "Archived":
            "Archiviert",
        "Archived build plans":
            "Archivierte Baupl\u00e4ne",
        "Restore selected":
            "Auswahl zur\u00fcckholen",
        "Shows the archived build plans. Archived plans are hidden here and can be restored at any time - nothing is deleted. To archive a completed plan, use \u201eArchive\u201c on its card.":
            "Zeigt die archivierten Baupl\u00e4ne. Archivierte Pl\u00e4ne sind hier ausgeblendet und lassen sich jederzeit zur\u00fcckholen - gel\u00f6scht wird nichts. Einen abgeschlossenen Plan archivierst du mit \u201eArchivieren\u201c auf seiner Karte.",
        "Moves this completed plan to the archive: it disappears from this list and from the profit overview, nothing is deleted. Bring it back with the \u201eArchive\u201c button on the right.":
            "Verschiebt diesen abgeschlossenen Plan ins Archiv: er verschwindet aus dieser Liste und aus der Gewinn-\u00dcbersicht, gel\u00f6scht wird nichts. Zur\u00fcck holst du ihn \u00fcber den Knopf \u201eArchiv\u201c rechts.",
        "Could not archive this plan - only completed plans that are not part of an open multi build plan can be archived.":
            "Dieser Plan lie\u00df sich nicht archivieren - das geht nur bei abgeschlossenen Pl\u00e4nen, die nicht zu einem offenen Multi-Bauplan geh\u00f6ren.",
        "{n} plan(s) archived - bring them back with \u201eArchive\u201c on the right.":
            "{n} Plan/Pl\u00e4ne archiviert - zur\u00fcck holst du sie \u00fcber \u201eArchiv\u201c rechts.",
        "The archive is empty. Use \u201eArchive\u201c on a completed plan to move it here.":
            "Das Archiv ist leer. Mit \u201eArchivieren\u201c auf einem abgeschlossenen Plan verschiebst du ihn hierher.",
        "Select one or more plans in the list first.":
            "W\u00e4hle zuerst einen oder mehrere Pl\u00e4ne in der Liste.",
        "Loosen the filters on the right, then press \u201eLoad deals\u201c again.":
            "Filter rechts lockern, dann noch einmal \u201eLoad deals\u201c dr\u00fccken.",
        "Market scanned \u2013 now load the deals":
            "Markt gescannt \u2013 jetzt die Deals laden",
        # ---- Runs statt Stueck (Discord, 16.09.2026) ----
        "Runs":
            "Runs",
        "Runs:":
            "Runs:",
        "Number of runs. One run yields {n} units - the plan keeps calculating in units.":
            "Anzahl Runs. Ein Run liefert {n} St\u00fcck \u2013 der Plan rechnet weiter in St\u00fcck.",
        "Switch the field between units and runs. Only offered for products that yield more than one unit per run.":
            "Schaltet das Feld zwischen St\u00fcck und Runs um. Gibt es nur bei Produkten, die mehr als ein St\u00fcck je Run liefern.",
        "= {q} units ({n} per run)":
            "= {q} St\u00fcck ({n} je Run)",
        "On (count corp hangars when building)":
            "An (Corp-Hangar beim Bauen mitzählen)",
        "Corp-Hangar {n}":
            "Corp-Hangar {n}",
        "round {n}":
            "Welle {n}",
        "Second listing of this character: start these copies once the first round has freed the slots (e.g. the next day).":
            "Zweite Auflistung dieses Charakters: diese Kopien starten, sobald die erste Welle die Slots freigegeben hat (z. B. am nächsten Tag).",
        "Load names":
            "Namen laden",
        "Fetches the division names of your corporation from ESI. Needs a linked character with the Director role and the corp permission.":
            "Holt die Division-Namen deiner Corporation aus ESI. Braucht einen verknüpften Charakter mit Director-Rolle und der Corp-Berechtigung.",
        "Corporation hangars (build)":
            "Corporation-Hangar (Bauen)",
        "Corp divisions":
            "Corp-Divisions",
        "On: the build plan, run planner and blueprints also count the hangar divisions ticked below - of every corporation your linked characters are in. One fetch per corporation, never per character. Needs the Director role in game and re-linking. Portfolio and Profits are NOT affected.":
            "An: Bauplan, Runplaner und Blaupausen zählen auch die unten angekreuzten Hangar-Divisions mit – von jeder Corporation, in der deine verknüpften Charaktere sind. Ein Abruf je Corporation, nie je Charakter. Braucht die Director-Rolle im Spiel und ein Neu-Verknüpfen. Portfolio und Profits sind NICHT betroffen.",
        "Which of the seven corp hangar divisions count as build stock. Nothing is counted until at least one is ticked.":
            "Welche der sieben Corp-Hangar-Divisions als Baubestand zählen. Solange keine angekreuzt ist, wird nichts gezählt.",
        "Corp divisions saved: {n}":
            "Corp-Divisions gespeichert: {n}",
        "No corp division selected – corp hangars count nothing.":
            "Keine Corp-Division gewählt – Corp-Hangar zählt nichts.",
        "Division names loaded.":
            "Division-Namen geladen.",
        "Re-link {names} first – the login has no corp permission yet.":
            "Erst {names} neu verknüpfen – die Anmeldung hat noch keine Corp-Berechtigung.",
        "No linked character holds the Director role – names cannot be loaded.":
            "Kein verknüpfter Charakter hat die Director-Rolle – Namen können nicht geladen werden.",
        "⚠ Corp hangars are ON, but no division is selected – Settings → Corporation.":
            "⚠ Corp-Hangar ist AN, aber keine Division gewählt – Einstellungen → Corporation.",
        "Corp stock: {corp} via {char} – {divs} ({n} rows)":
            "Corp-Bestand: {corp} über {char} – {divs} ({n} Zeilen)",
        "⚠ Re-link {names}: linked before the corp switch was turned on, the login has no corp permission yet.":
            "⚠ {names} neu verknüpfen: vor dem Einschalten des Corp-Schalters verknüpft, die Anmeldung hat noch keine Corp-Berechtigung.",
        "⚠ No linked character holds the Director role in {corps} – that corp hangar is NOT counted.":
            "⚠ Kein verknüpfter Charakter hat die Director-Rolle in {corps} – dieser Corp-Hangar wird NICHT gezählt.",
        "No matching assets found in stock":
            "Keine passenden Assets auf Lager gefunden",
        "Assets subtracted (build structures only) \u2013 {n} material(s) reduced \u2713":
            "Assets abgezogen (nur Bau-Strukturen) \u2013 {n} Material(ien) reduziert \u2713",
        "Added to the blacklist: ":
            "Auf die Blacklist: ",
        "Fetching order book prices \u2026":
            "Orderbuch-Preise werden geholt \u2026",
        "no blueprints of your own":
            "keine eigenen Blaupausen",
        "Plan frozen \u2713":
            "Plan eingefroren \u2713",
        "Back to live prices & live stock":
            "Wieder Live-Preise & Live-Bestand",
        "{name}: <b>{k}</b> copies ({j} jobs \u2013 {g} runs)":
            "{name}: <b>{k}</b> Kopien ({j} Jobs \u2013 {g} Runs)",
        " \u00b7 +{n} more":
            " \u00b7 +{n} weitere",
        "missing completely \u2013 buy {n}":
            "fehlt komplett \u2013 {n} kaufen",
        "\u26a0 {n} item missing completely:":
            "\u26a0 {n} Item fehlt komplett:",
        "\u26a0 {n} items missing completely:":
            "\u26a0 {n} Items fehlen komplett:",
        "Classification of the items (group \u2192 rig category):":
            "Einordnung der Items (Gruppe \u2192 Rig-Kategorie):",
        " (ready!)":
            " (fertig!)",
        "Not profitable at any quantity in this range":
            "In diesem Bereich bei keiner Menge profitabel",
        "Cost/unit":
            "Kosten/Stk",
        "Calculating optimal quantity \u2026":
            "Optimale Menge berechnen \u2026",
        "{name}: name not recognised":
            "{name}: Name nicht erkannt",
        # Sitzung 17, Block 3: main_window
        " units":
            " Stk",
        "SDE error: ":
            "SDE-Fehler: ",
        "Min below \u00d8 %":
            "Min unter \u00d8 %",
        "Min drop %":
            "Min Drop %",
        "Min margin %":
            "Min Marge %",
        "Invention: {n} item(s) with own BPCs":
            "Invention: {n} Item(s) mit eigenen BPCs",
        "{n} item(s) with own blueprints found \u2713":
            "{n} Item(s) mit eigenen Blaupausen gefunden \u2713",
        " ISK/unit":
            " ISK/Stk",
        "React":
            "Reakt",
        "Inv":
            "Inv",
        "\u2014 (load skills)":
            "\u2014 (Skills laden)",
        "Job slots loaded \u2713":
            "Job-Slots geladen \u2713",
        "Loading skills \u2026":
            "Skills laden \u2026",
        "Build \u2212{p} % time":
            "Bau \u2212{p} % Zeit",
        "System index error: ":
            "System-Index-Fehler: ",
        "Nothing to buy":
            "Nichts zu kaufen",
        "\u201e{name}\u201c completed \u2713":
            "\u201e{name}\u201c abgeschlossen \u2713",
        " \u00b7 reservation released":
            " \u00b7 Reservierung freigegeben",
        "no market scan":
            "kein Markt-Scan",
        "Sell/unit":
            "Verkauf/Stk",
        "\u26a0 {name} blueprint (missing)":
            "\u26a0 {name} Blueprint (fehlt)",
        "Reactions stage 1 (Intermediate)":
            "Reaktionen Stufe 1 (Intermediate)",
        "Reactions stage 2 (Composite)":
            "Reaktionen Stufe 2 (Composite)",
        "Components (incl. fuel blocks)":
            "Komponenten (mit Fuel Blocks)",
        "Reaction \u00b7 stage 1":
            "Reaktion \u00b7 Stufe 1",
        "Reaction \u00b7 stage 2":
            "Reaktion \u00b7 Stufe 2",
        "\u2697 Reactions \u2013 Intermediate (ingredients)":
            "\u2697 Reaktionen \u2013 Intermediate (Zutaten)",
        "\u2697 Reactions \u2013 Composite (needs stage 1)":
            "\u2697 Reaktionen \u2013 Composite (braucht Stufe 1)",
        "Contract scan error: ":
            "Contract-Scan-Fehler: ",
        "Below \u00d8":
            "Unter \u00d8",
        "Price crash":
            "Preis-Crash",
        "{n} covered":
            "{n} gedeckt",
        "{n} partial":
            "{n} teilweise",
        "{n} missing":
            "{n} fehlt",
        "Stock spread across:":
            "Bestand verteilt auf:",
        "{n} {what} copied \u2713 \u2013 {k} without a resolved name skipped ({names})":
            "{n} {what} kopiert \u2713 \u2013 {k} ohne aufgel\u00f6sten Namen ausgelassen ({names})",
        "{n} {what} copied \u2713 (EVE multibuy format)":
            "{n} {what} kopiert \u2713 (EVE-Multibuy-Format)",
        "{name} \u00b7 output {q}/run \u00b7 floor/unit {v}":
            "{name} \u00b7 Output {q}/Run \u00b7 Boden/Stk {v}",
        " \u00b7 of which invention {v}":
            " \u00b7 davon Invention {v}",
        "(none)":
            "(keine)",
        "Station \u201e{name}\u201c saved.":
            "Station \u201e{name}\u201c gespeichert.",
        "Station \u201e{name}\u201c set as build location \u2713":
            "Station \u201e{name}\u201c als Bauort gesetzt \u2713",
        "Structure \u201e{name}\u201c set as build location \u2713":
            "Struktur \u201e{name}\u201c als Bau-Ort gesetzt \u2713",
        "Daily volume \u2248 {v} units/day":
            "Tagesvolumen \u2248 {v} Stk/Tag",
        "Quantity {n} copied \u2713":
            "Menge {n} kopiert \u2713",
        "Quantity set \u2713 ({n})":
            "Menge gesetzt \u2713 ({n})",
        "Export error: ":
            "Export-Fehler: ",
        "\u00d8 price":
            "\u00d8-Preis",
        "Login failed":
            "Login fehlgeschlagen",
        "{name}: {n} units   (remaining need {need}, on hand {have}, remaining production {prod})":
            "{name}: {n} Stk   (Restbedarf {need}, da {have}, Rest-Produktion {prod})",
        "Comparing characters \u2026":
            "Vergleiche Charaktere \u2026",
        "Price copied \u2713":
            "Preis kopiert \u2713",
        # Sitzung 17: Berechtigungs-Schalter
        "Switched on and saved. Now re-link your character (Characters tab) so EVE grants the permission.":
            "Eingeschaltet und gespeichert. Jetzt den Charakter neu verkn\u00fcpfen (Reiter Charaktere), damit EVE die Berechtigung erteilt.",
        "Switched off and saved.":
            "Ausgeschaltet und gespeichert.",
        "Fixed at 0.25 % in NPC stations \u2013 CCP sets this rate, it cannot be changed.":
            "In NPC-Stationen fest auf 0,25 % \u2013 diesen Satz legt CCP fest, er l\u00e4sst sich nicht \u00e4ndern.",
        "Station":
            "Station",
        "\u2014 none \u2014":
            "\u2014 keine \u2014",
        "\u26a0 No structure for: {stages}. Reactions REQUIRE a refinery with a reactor module \u2013 they cannot run in an NPC station at all. Job fees are calculated with system cost index 0, so the profit shown here is too high.":
            "\u26a0 Keine Struktur f\u00fcr: {stages}. Reaktionen BRAUCHEN eine Refinery mit Reactor-Modul \u2013 in einer NPC-Station gehen sie \u00fcberhaupt nicht. Die Anlagegeb\u00fchren werden mit Systemkostenindex 0 gerechnet, der hier gezeigte Gewinn ist also zu hoch.",
        "\u26a0 No structure for: {stages}. Job fees are calculated with system cost index 0, so the profit shown here is too high. Add a structure or an NPC station under Setup \u2192 Structures.":
            "\u26a0 Keine Struktur f\u00fcr: {stages}. Die Anlagegeb\u00fchren werden mit Systemkostenindex 0 gerechnet, der hier gezeigte Gewinn ist also zu hoch. Unter Setup \u2192 Strukturen eine Struktur oder NPC-Station anlegen.",
        "These assignments are impossible in EVE and are being ignored: {list}. Reactions only run in a refinery with a reactor module; a refinery can do nothing else. The automatic choice is used instead \u2013 pick a suitable structure below to make it explicit.":
            "Diese Zuweisungen gibt es in EVE nicht, sie werden ignoriert: {list}. Reaktionen laufen nur in einer Refinery mit Reactor-Modul; eine Refinery kann sonst nichts. Stattdessen greift die Auto-Wahl \u2013 unten eine passende Struktur w\u00e4hlen, um es festzulegen.",
        "Only this plan's structures (for structures in different regions)":
            "Nur die Strukturen dieses Plans (f\u00fcr Strukturen in verschiedenen Regionen)",
        "WHERE stock counts:\nOnly build structures \u2013 items at all your linked build structures (default).\nOnly this plan's structures \u2013 only the structures this plan actually uses; for people whose structures sit in different regions, so material in the wrong region is not counted.\nEverywhere \u2013 all assets of all pool characters, wherever they are (when you pull everything together anyway).":
            "WO Bestand z\u00e4hlt:\nNur Bau-Strukturen \u2013 Material in allen verkn\u00fcpften Bau-Strukturen (Standard).\nNur die Strukturen dieses Plans \u2013 nur die Strukturen, die dieser Plan wirklich benutzt; f\u00fcr Leute, deren Strukturen in verschiedenen Regionen liegen, damit Material in der falschen Region nicht z\u00e4hlt.\n\u00dcberall \u2013 alle Assets aller Pool-Charaktere, wo auch immer sie liegen (wenn man ohnehin alles zusammenzieht).",
        ", of which {n} reserved by other build plans":
            ", davon {n} von anderen Baupl\u00e4nen reserviert",
        "\u26a0 Own T2 BPC: the invention settings above do not apply. ME {me} % / TE {te} % come from your own copy (the worst-researched one you own) and are what is being calculated. Change them if you want.":
            "\u26a0 Eigene T2-BPC: die Invention-Einstellungen dar\u00fcber wirken nicht. ME {me} % / TE {te} % stammen von deiner eigenen Kopie (der am schlechtesten erforschten, die du besitzt) und werden so gerechnet. Du kannst sie \u00e4ndern.",
        "\u26a0 Own T2 BPC: the invention settings above do not apply. No copy of your own was found via ESI, so ME/TE stay at 0/0 and 0/0 is what is being calculated \u2013 enter your own values.":
            "\u26a0 Eigene T2-BPC: die Invention-Einstellungen dar\u00fcber wirken nicht. \u00dcber ESI wurde keine eigene Kopie gefunden, deshalb bleiben ME/TE auf 0/0 und es wird auch mit 0/0 gerechnet \u2013 trage deine eigenen Werte ein.",
        "Changed \u2013 applying it to the build plan \u2026":
            "Ge\u00e4ndert \u2013 wird auf den Bauplan angewendet \u2026",
        "\u2014 system not found \u2014":
            "\u2014 System nicht gefunden \u2014",
        "\u2014 choose a system first \u2014":
            "\u2014 erst ein System w\u00e4hlen \u2014",
        "\u2014 no NPC station in this system \u2014":
            "\u2014 keine NPC-Station in diesem System \u2014",
        "Checking station \u2026":
            "Station wird gepr\u00fcft \u2026",
        "Easiest: in game right-click the structure or NPC station \u2192 \u201eCopy info\u201c, then paste here (the copied link contains the ID).\n\nAlternatively enter the ID directly. For a player structure your character needs docking/market access there; an NPC station needs nothing.":
            "Am einfachsten: im Spiel Rechtsklick auf die Struktur oder NPC-Station \u2192 \u201eInfo kopieren\u201c, dann hier einf\u00fcgen (der kopierte Link enth\u00e4lt die ID).\n\nAlternativ die ID direkt eingeben. Bei einer Spielerstruktur braucht dein Charakter dort Andock-/Marktzugang; eine NPC-Station braucht nichts.",
        "Structures not accessible":
            "Strukturen nicht zug\u00e4nglich",
        "{n} structure(s) from your assets/orders could not be opened \u2013 your character has no docking access there. That is normal: you can have orders or leftover material in a structure without being allowed to dock, and access can be withdrawn later.\n\nThe permission itself is in place, so there is NOTHING for you to fix. You cannot build in those structures anyway.":
            "{n} Struktur(en) aus deinen Assets/Orders lie\u00dfen sich nicht \u00f6ffnen \u2013 dein Charakter hat dort kein Andockrecht. Das ist normal: man kann Orders oder liegengebliebenes Material in einer Struktur haben, ohne andocken zu d\u00fcrfen, und der Zugang kann sp\u00e4ter entzogen werden.\n\nDie Berechtigung selbst ist vorhanden, es gibt also NICHTS zu tun. Bauen kannst du in diesen Strukturen ohnehin nicht.",
        "Structure permission missing":
            "Struktur-Berechtigung fehlt",
        "{n} structure(s) found in your assets/orders, but EVE refused to reveal their names \u2013 the character is linked without the structure permission.\n\nSwitch \u201eStructure markets\u201c on in the settings, then re-link the character (Characters tab).":
            '{n} Struktur(en) in deinen Assets/Orders gefunden, aber EVE verweigert ihre Namen – der Charakter ist ohne Struktur-Berechtigung verknüpft.\n\nIn den Einstellungen „Struktur-Märkte“ einschalten und den Charakter neu verknüpfen (Reiter Charaktere).',
        # Sitzung 17: Regional-Spalten
        "Sell (source)":
            "Sell-Preis (Quelle)",
        "Buy order (destination)":
            "Kaufgebot (Ziel)",
        "What you pay at the source: the average price when you buy up its cheapest sell orders (for a realistic quantity, so a single cheap order cannot distort the margin).":
            "Was du an der Quelle zahlst: der Durchschnittspreis, wenn du ihre g\u00fcnstigsten Sell-Orders leerkaufst (f\u00fcr eine realistische Menge, damit eine einzelne billige Order die Marge nicht verf\u00e4lscht).",
        "Destination price the profit is calculated with. Via sell order: the cheapest sell order there, but never more than what was really paid there on average in the last 30 days. Immediately: its highest buy order.":
            "Zielpreis, mit dem der Gewinn gerechnet wird. Per Sell-Order: die günstigste Sell-Order dort, aber nie mehr, als dort in den letzten 30 Tagen im Schnitt wirklich bezahlt wurde. Sofort: das höchste Kaufgebot.",
        # Sitzung 17: Ladetexte (label=/status)
        "Build plan {name} \u2026":
            "Bauplan {name} \u2026",
        "Loading source order book \u2026 (whole region, may take a while)":
            "Lade Quell-Orderbuch \u2026 (ganze Region, kann dauern)",
        "Loading destination order book \u2026 (whole region, may take a while)":
            "Lade Ziel-Orderbuch \u2026 (ganze Region, kann dauern)",
        "Comparing prices & calculating margin \u2026":
            "Vergleiche Preise & rechne Marge \u2026",
        "Sell prices {hub} \u2026":
            "Sell-Preise {hub} \u2026",
        "Reading skills & standings \u2026":
            "Lese Skills & Standings \u2026",
        "ESI blueprint ownership \u2026":
            "ESI-Blueprint-Besitz \u2026",
        "Order book prices \u2026":
            "Orderbuch-Preise \u2026",
        "Optimising \u2026":
            "Optimieren \u2026",
        "Fetching order book \u2026":
            "Orderbuch-Abruf \u2026",
        # Sitzung 17: Nutzer-Screenshots (Profits, Transactions, Settings, Industry)
        "Period:":
            "Zeitraum:",
        "\u00d8 margin":
            "\u00d8 Marge",
        "Show":
            "Anzeigen",
        "Station {id}":
            "Station {id}",
        "ESI client ID":
            "ESI Client-ID",
        "Callback port":
            "Callback-Port",
        "Target margin":
            "Ziel-Marge",
        "Sales tax":
            "Sales Tax",
        "Broker fee (NPC)":
            "Broker Fee (NPC)",
        "Broker fee (structure)":
            "Broker Fee (Struktur)",
        "Profitable production (T1)":
            "Lohnende Produktion (T1)",
        "Profitable production (T2)":
            "Lohnende Produktion (T2)",
        "Reactions only":
            "Reaktionen",
        "Rigs (T1 + T2)":
            "Rigs (T1 + T2)",
        "Reaction \u2212{p} % time":
            "Reaktion \u2212{p} % Zeit",
        "Skills: ":
            "Skills: ",
        "Price history: {name}":
            "Kursverlauf: {name}",
        "Buffer:":
            "Puffer:",
        "Name":
            "Name",
        "System":
            "System",
        "Real EVE structure":
            "Echte EVE-Struktur",
        "Structure {id}":
            "Struktur {id}",
        "Sell order":
            "Sell-Order",
        "Inventory":
            "Inventar",
        "Spread":
            "Spanne",
        "Fast turnover":
            "Stunden",
        "Low competition":
            "Konkurrenz",
        "Niche":
            "Nische",
        "Capital-efficient":
            "Kapital",
        "Flip":
            "Flip",
        "via:":
            "durch:",
        "Margin: {v} %":
            "Marge: {v} %",
        "Own haul":
            "Eigene Fahrt",
        "Extra costs":
            "Zusatzkosten",
        "Cargo hold:":
            "Frachtraum:",
        "Raw materials:":
            "Rohmaterial:",
        "Facility tax":
            "Facility-Tax",
        "Blueprint ME":
            "Blueprint-ME",
        "Blueprint TE":
            "Blueprint-TE",
        "Invention":
            "Invention",
        "Exact: ":
            "Exakt: ",
        "Fuel":
            "Treibstoff",
        "stage {n}":
            "St.{n}",
        # Sitzung 17: Discord-Knopf
        "Discord":
            "Discord",
        "Videos":
            "Videos",
        "Video tutorials on YouTube, in order. Opens in your browser.":
            "Video-Anleitungen auf YouTube, in der richtigen Reihenfolge. \u00d6ffnet sich im Browser.",
        "Videos (YouTube)":
            "Videos (YouTube)",
        "Community server: questions, bug reports and feature requests. Opens in your browser.":
            "Community-Server: Fragen, Fehlermeldungen und W\u00fcnsche. \u00d6ffnet sich im Browser.",
        # Sitzung 17: eigene Anzeige-Helfer (kpi_card, _collapsible, addRow)
        "Invested (held)":
            "Investiert (gehalten)",
        "Item value (net)":
            "Item-Wert (netto)",
        "Rig slot {n}":
            "Rig-Slot {n}",
        "Expected profit":
            "Erwarteter Gewinn",
        "Trades":
            "Trades",
        "Blacklist":
            "Blacklist",
        "With the science slots of your ticked characters: a job starts as soon as a slot is free. Two copy jobs from the same original run one after the other.":
            "Mit den Science-Slots deiner angekreuzten Charaktere: ein Job startet, sobald ein Slot frei ist. Zwei Kopierjobs vom selben Original laufen nacheinander.",
        "{name} {q} per attempt \u00b7 {n} total":
            "{name} {q} je Versuch \u00b7 {n} gesamt",
        "CAPITAL SHIPS (BUILD COST, NO MARKET PRICE)":
            "CAPITAL-SCHIFFE (BAUKOSTEN, KEIN MARKTPREIS)",
        # Sitzung 17: Fortschritt beim Rezeptdaten-Download
        "Unpacking and importing \u2026":
            "Entpacken und Einlesen \u2026",
        "Downloading \u2026 {n} of {total} MB":
            "Lade herunter \u2026 {n} von {total} MB",
        "Downloading \u2026 {n} MB":
            "Lade herunter \u2026 {n} MB",
        # Sitzung 17: Verlaufsladen fortsetzen / stoppen
        "Stop loading histories":
            "Verlaufsladen stoppen",
        "Continuing to load price histories from last time \u2026":
            "Setze das Laden der Preisverl\u00e4ufe vom letzten Mal fort \u2026",
        "Stop loading histories?":
            "Verlaufsladen stoppen?",
        "Without the missing price histories, Daytrade, Swing Trade and Regional Trading stay thin, and the Build tab rates demand as unknown.\n\nIf you stop now, the loading will NOT continue on its own \u2013 normal deal runs only add about 350 histories each.\nEverything fetched so far stays saved.\n\nStop anyway?":
            "Ohne die fehlenden Preisverl\u00e4ufe bleiben Daytrade, Swing Trade und Regional Trading d\u00fcnn, und der Bauen-Tab bewertet den Absatz als unbekannt.\n\nWenn du jetzt stoppst, l\u00e4dt es NICHT von selbst weiter \u2013 normale Deals-L\u00e4ufe holen nur je etwa 350 Verl\u00e4ufe dazu.\nAlles bisher Geholte bleibt gespeichert.\n\nTrotzdem stoppen?",
        "Stop":
            "Stoppen",
        "Keep loading":
            "Weiterladen",
        "Stopping \u2026 what was fetched stays saved.":
            "Stoppe \u2026 bisher Geholtes bleibt gespeichert.",
        # Sitzung 17: Bau-Strukturen aus Funden anlegen
        "Create entries":
            "Eintr\u00e4ge anlegen",
        "Only save as locations":
            "Nur als Orte speichern",
        # ---- Auswahl je Struktur (emm984) ----
        "Tick the structures you build in. Name, type, system, security, cost index and the link are filled in \u2013 you only add the rigs.":
            "Hake die Strukturen an, in denen du baust. Name, Typ, System, Sicherheit, Kostenindex und die Verkn\u00fcpfung werden ausgef\u00fcllt \u2013 du tr\u00e4gst nur noch die Rigs ein.",
        "Create entries ({n})":
            "Eintr\u00e4ge anlegen ({n})",
        "already linked":
            "schon verkn\u00fcpft",
        "not a structure you can build in":
            "keine Struktur, in der man baut",
        "Build structures created":
            "Bau-Strukturen angelegt",
        "Created:":
            "Angelegt:",
        "Skipped:":
            "\u00dcbersprungen:",
        "\n\nStill to do: enter the rigs \u2013 click \u201eEdit\u201c on each structure.":
            "\n\nNoch zu tun: die Rigs eintragen \u2013 bei jeder Struktur auf \u201eBearbeiten\u201c klicken.",
        "Could not load the structure details: ":
            "Struktur-Details konnten nicht geladen werden: ",
        "These can become build structures:":
            "Daraus k\u00f6nnen Bau-Strukturen werden:",
        # Sitzung 17: Update-Meldung mit Knoepfen
        "There is a newer version of {name}.\n\nYour version: {own}\nOn GitHub: {new}\n\nThe tool does NOT update itself: download the new EXE and replace the old one. Your settings and your journal stay \u2013 they live elsewhere.\n\nQuestions? Ask on Discord.":
            "Es gibt eine neuere Version von {name}.\n\nDeine Version: {own}\nAuf GitHub: {new}\n\nDas Werkzeug aktualisiert sich NICHT selbst: neue EXE herunterladen und die alte ersetzen. Einstellungen und Journal bleiben \u2013 sie liegen woanders.\n\nFragen? Frag im Discord.",
        "Open download page":
            "Download-Seite \u00f6ffnen",
        # Sitzung 17: Spalte Gewinn/m3 in My blueprints
        "Profit per unit \u00f7 packaged volume of the finished item (m\u00b3). Freight thinking: what a full cargo hold earns. \u2013 when the volume is unknown.":
            "Gewinn pro St\u00fcck \u00f7 verpacktes Volumen des fertigen Items (m\u00b3). Frachtdenken: was ein voller Frachtraum einbringt. \u2013 wenn das Volumen unbekannt ist.",
        "Could not load the orders: ":
            "Die Orders konnten nicht geladen werden: ",
        # Sitzung 17: Hinweis auf Orders an anderen Orten
        "{n} more orders are at other locations: {list} \u2013 switch the hub at the top to see them.":
            "{n} weitere Orders liegen an anderen Orten: {list} \u2013 stelle oben den Hub um, um sie zu sehen.",
        "Open releases page":
            "Releases-Seite \u00f6ffnen",
        "Could not check ({why}).":
            "Pr\u00fcfung nicht m\u00f6glich ({why}).",
        # Sitzung 17: kurz statt Roman (Nutzer)
        "Purchase price unknown.":
            "Kaufpreis unbekannt.",
        "\u26a0 Purchase price unknown \u2013 no loss check. Check the price yourself.":
            "\u26a0 Kaufpreis unbekannt \u2013 keine Verlust-Pr\u00fcfung. Preis selbst pr\u00fcfen.",
        # Sitzung 17: klarere Namen fuer die Paste-Stock-Haken
        "Keep after ESI updates":
            "Behalten, auch nach ESI-Aktualisierung",
        "Ignore ESI \u2013 use this list only":
            "ESI ignorieren \u2013 nur diese Liste",
        "T1 hulls & bases":
            "T1-H\u00fcllen & Basis-Items",
        "Plan frozen \u2013 this would change the plan. Unfreeze first (button \u201ePlan frozen \u2026\u201c at the top).":
            "Plan eingefroren \u2013 das w\u00fcrde den Plan \u00e4ndern. Erst auftauen (Knopf \u201ePlan eingefroren \u2026\u201c oben).",
        # Sitzung 17: Warnung vor dem Auftauen
        "Unfreeze plan?":
            "Plan auftauen?",
        "Unfreeze":
            "Auftauen",
        "Keep frozen":
            "Eingefroren lassen",
        "The plan is recalculated with today's prices and stock. Build/buy decisions and the run planner order can change \u2013 material you already bought may then no longer fit the plan.":
            "Der Plan wird mit den heutigen Preisen und Best\u00e4nden neu gerechnet. Kauf/Bau-Entscheidungen und die Reihenfolge im Runplaner k\u00f6nnen sich \u00e4ndern \u2013 schon gekauftes Material passt dann eventuell nicht mehr zum Plan.",
        "\u26a0 ESI has credited {n} runs of progress since the freeze. Unfreezing + refreezing resets this clock: the plan plans the FULL quantity again and the shopping list grows accordingly.":
            "\u26a0 ESI hat seit dem Einfrieren {n} Runs Fortschritt gutgeschrieben. Auftauen + neu einfrieren setzt diese Uhr zur\u00fcck: der Plan plant wieder das VOLLE Soll, und die Einkaufsliste w\u00e4chst entsprechend.",
        "Unfreeze?":
            "Auftauen?",
        "several":
            "mehrere",
        "GitHub was not reachable.":
            "GitHub war nicht erreichbar.",
        "Reactions \u2013 Intermediate":
            "Reaktionen \u2013 Intermediate",
        "Reactions \u2013 Composite":
            "Reaktionen \u2013 Composite",
        "Build components (advanced/capital/hybrid components etc.).":
            "Baukomponenten (Advanced/Capital/Hybrid Components etc.).",
        "Build plan \u201e{name}\u201c saved \u2713":
            "Bauplan \u201e{name}\u201c gespeichert \u2713",
        "material reserved":
            "Material reserviert",
        # Sitzung 17: Hinweise in leeren Listen
        "No market data yet":
            "Noch keine Marktdaten",
        "Fetches the current prices. It blinks when prices are missing or older than 5 minutes. Settings can load them for you.":
            "Holt die aktuellen Preise. Er blinkt, wenn Preise fehlen oder älter als 5 Minuten sind. In den Einstellungen geht es auch automatisch.",
        "top {n} of {all}":
            "die ersten {n} von {all}",
        "Last state from {when}, updating":
            "Letzter Stand von {when}, wird aktualisiert",
        "No blueprints searched yet":
            "Noch keine Blaupausen gesucht",
        "No blueprints loaded yet":
            "Noch keine Blaupausen geladen",
        "Nothing here yet":
            "Noch nichts vorhanden",
        "Loading your portfolio \u2026":
            "Portfolio wird geladen \u2026",
        "Wallet, assets, orders and prices are being fetched from ESI.":
            "Wallet, Bestand, Orders und Preise kommen gerade von ESI.",
        "\u27f3 Loading portfolio + prices \u2026 {s} s":
            "\u27f3 Lade Portfolio + Preise \u2026 {s} s",
        "\u27f3 Market scan \u2026 {s} s":
            "\u27f3 Markt-Scan \u2026 {s} s",
        "The market scan runs in the background. Daytrade, Swing Trade and Regional Trading fill in afterwards.":
            "Der Markt-Scan l\u00e4uft im Hintergrund. Daytrade, Swing Trade und Regional Trading f\u00fcllen sich danach.",
        "Wallet, assets, orders and prices are being fetched from ESI in the background. You can already use the tool.":
            "Wallet, Bestand, Orders und Preise werden im Hintergrund von ESI geholt. Du kannst das Tool schon benutzen.",
        "No transactions yet":
            "Noch keine Transaktionen",
        "Link a character under \u201eCharacters\u201c.":
            "Charakter unter \u201eCharaktere\u201c verlinken.",
        # Sitzung 17: Tutorial
        "Tutorial":
            "Tutorial",
        "Guided tour through EVE-MoMa. You can keep working while it runs.":
            "Gef\u00fchrte Tour durch EVE-MoMa. Du kannst nebenher weiterarbeiten.",
        "What would you like to see first?":
            "Was m\u00f6chtest du zuerst sehen?",
        "Trading":
            "Trading",
        "Would you like to see the other part as well?":
            "M\u00f6chtest du auch den anderen Teil sehen?",
        "No thanks":
            "Nein danke",
        "Would you like a short guided tour?":
            "M\u00f6chtest du eine kurze gef\u00fchrte Tour?",
        "Yes":
            "Ja",
        "No":
            "Nein",
        "You can start the tour again any time with the button on the bottom left.":
            "Du kannst die Tour jederzeit \u00fcber den Knopf links unten neu starten.",
        "Back":
            "Zur\u00fcck",
        "Back to the previous tab.":
            "Zur\u00fcck zum vorherigen Reiter.",
        "Next":
            "Weiter",
        "Finish":
            "Fertig",
        "Cancel tour":
            "Tour abbrechen",
        # Sitzung 17: Tutorial-Schritte
        "Welcome to EVE-MoMa":
            "Willkommen bei EVE-MoMa",
        "This tour shows you the industry side. You can set things up as you go.":
            "Diese Tour zeigt dir die Industrieseite. Du kannst nebenher gleich einrichten.",
        "The Industry tab":
            "Der Bauen-Tab",
        "Everything about building lives here. The panel on the right is your starting point.":
            "Alles rund ums Bauen steckt hier. Die Leiste rechts ist dein Ausgangspunkt.",
        "Structures first":
            "Zuerst die Strukturen",
        "Create a build plan":
            "Einen Bauplan anlegen",
        "Decides what you make yourself. 'Production depth' switches whole stages at once.":
            "Entscheidet, was du selbst herstellst. 'Fertigungstiefe' schaltet ganze Stufen auf einmal um.",
        "Save and freeze":
            "Speichern und einfrieren",
        "Freeze before you buy: prices and quantities stay fixed. A frozen plan cannot be changed until you unfreeze it.":
            "Vor dem Einkauf einfrieren: Preise und Mengen bleiben fest. Ein eingefrorener Plan l\u00e4sst sich erst nach dem Auftauen \u00e4ndern.",
        "That is the industry side":
            "Das war die Industrieseite",
        "You can start this tour again any time with the button on the bottom left.":
            "Du kannst diese Tour jederzeit \u00fcber den Knopf links unten neu starten.",
        "This tour shows you the trading side in a few short steps. You can keep clicking in the tool while it runs.":
            "Diese Tour zeigt dir in wenigen Schritten die Handelsseite. Du kannst nebenher weiterklicken.",
        "Your hub":
            "Dein Hub",
        "This fetches the prices. Without it the deal lists stay empty.":
            "Das holt die Preise. Ohne ihn bleiben die Deal-Listen leer.",
        "Shows you when to sell an item and when to hold it a little longer until the margin is right \u2013 you read that off the \u201eStatus\u201c column.":
            "Zeigt dir, wann du ein Item verkaufen solltest und wann du es noch etwas h\u00e4ltst, bis die Marge stimmt \u2013 abzulesen in der Spalte \u201eStatus\u201c.",
        "Real profit per item after your sales tax and broker fees.":
            "Echter Gewinn je Item, nach deiner Steuer und den Broker-Geb\u00fchren.",
        "Every buy and sell EVE reports. This is where profit comes from.":
            "Jeder Kauf und Verkauf, den EVE meldet. Daraus entsteht der Gewinn.",
        "The price of a single item over time - useful before you commit to a big buy.":
            "Der Preis eines Items \u00fcber die Zeit - n\u00fctzlich vor einem gro\u00dfen Einkauf.",
        "Buy and sell at the SAME station: you profit from the gap between buy and sell orders.":
            "Kaufen und verkaufen an DERSELBEN Station: du verdienst an der Spanne zwischen Kauf- und Verkaufsorder.",
        "Buy low now, sell later when the price returns to normal. Needs patience, not a second station.":
            "Jetzt g\u00fcnstig kaufen, sp\u00e4ter verkaufen, wenn der Preis zur\u00fcckkommt. Braucht Geduld, keine zweite Station.",
        "That is the trading side":
            "Das war die Handelsseite",
        "Open a build plan now":
            "\u00d6ffne jetzt einen Bauplan",
        "Do the highlighted step first \u2013 then this continues by itself.":
            "Mach zuerst den blinkenden Schritt \u2013 dann geht es von selbst weiter.",
        "Everything is calculated for this market. Pick the station you trade at - your own structures can be added later.":
            "Alles wird f\u00fcr diesen Markt gerechnet. W\u00e4hle die Station, an der du handelst - eigene Strukturen kommen sp\u00e4ter dazu.",
        "Link your characters here - wallet, assets and orders come from them. A player structure becomes a hub with the \u201e+\u201c button next to the hub at the top.":
            "Hier verlinkst du deine Charaktere - Wallet, Bestand und Orders kommen von ihnen. Eine Player-Struktur wird mit dem \u201e+\u201c-Knopf neben dem Hub oben zum Hub.",
        "Sales tax, broker fees, colour theme and interface size. Worth a look once.":
            "Steuer, Broker-Geb\u00fchren, Farbwelt und Oberfl\u00e4chen-Gr\u00f6\u00dfe. Einmal ansehen lohnt sich.",
        # Sitzung 17: Tutorial-Schritte Handels-Tabs
        "Strategy and presets":
            "Strategie und Presets",
        "The two dropdowns decide WHAT is searched for. Start with a preset - it sets all the filters for you.":
            "Die zwei Auswahlfelder entscheiden, WONACH gesucht wird. Fang mit einem Preset an - es setzt alle Filter f\u00fcr dich.",
        "Same idea as in Daytrade: the preset sets the filters. Here they look for prices that dropped below their usual level.":
            "Wie bei Daytrade: das Preset setzt die Filter. Hier suchen sie Preise, die unter ihr \u00fcbliches Niveau gefallen sind.",
        "Two hubs instead of one":
            "Zwei Hubs statt einem",
        "Different from the other two: here you pick where you BUY and where you SELL. The hub at the top is not used.":
            "Anders als bei den anderen zwei: hier w\u00e4hlst du, wo du KAUFST und wo du VERKAUFST. Der Hub oben wird nicht benutzt.",
        "The strategy sets the filters - for example freight-efficient, which prefers profit per cubic metre.":
            "Die Strategie setzt die Filter - zum Beispiel frachteffizient, das Gewinn je Kubikmeter bevorzugt.",
        "Nothing loads without a hub: the list is built for the hub selected at the top.":
            "Ohne Hub l\u00e4dt nichts: die Liste wird f\u00fcr den Hub gebaut, der oben ausgew\u00e4hlt ist.",
        "Same here: without a hub selected at the top nothing is loaded.":
            "Auch hier: ohne oben gew\u00e4hlten Hub wird nichts geladen.",
        "Buy in one region, sell in another. You can enter your own freight cost per m\u00b3 - the profit is calculated after it.":
            "In einer Region kaufen, in einer anderen verkaufen. Du kannst deine eigenen Frachtkosten je m\u00b3 eintragen - der Gewinn wird danach gerechnet.",
        "Who buys, who sells":
            "Wer kauft, wer verkauft",
        "The character who buys and the one who sells - their skills set the fees. The same character twice is fine.":
            "Der Charakter, der kauft, und der, der verkauft - ihre Skills bestimmen die Geb\u00fchren. Zweimal derselbe ist auch in Ordnung.",
        "Nothing loads until BOTH hubs are picked. The hub at the top does not matter here.":
            "Es l\u00e4dt erst, wenn BEIDE Hubs gew\u00e4hlt sind. Der Hub oben spielt hier keine Rolle.",
        "Click the highlighted button and type an item, for example \u201eRetribution\u201c - the next steps then explain the tabs on YOUR plan.":
            "Klick den blinkenden Knopf und tippe ein Item, zum Beispiel \u201eRetribution\u201c - die n\u00e4chsten Schritte erkl\u00e4ren dann die Reiter an DEINEM Plan.",
        # ---- Sitzung 22: Texte, die bis dahin DEUTSCH in der englischen
        # Oberflaeche standen. Kein Scanner meldete sie - sie laufen ueber
        # eigene Helfer (_flash_tip, parts.append, _dv_label) oder ihre
        # Woerter fehlten in de_scan4s Handliste. Gefunden hat sie
        # de_scan5.py, der sein Vokabular aus genau diesem Katalog zieht.
        "{v}% success": "{v}% Erfolg",
        "Material cost ({me}% ME)": "Materialkosten ({me}% ME)",
        "No decryptor": "Kein Decryptor",
        "realistically you sell ~{n}/week": "realistisch verkaufst du ~{n}/Woche",
        "Best profit: {qty} \u00b7 {isk}": "Bester Gewinn: {qty} \u00b7 {isk}",
        "Profitable throughout the calculated range (up to {qty})":
            "Im gerechneten Bereich durchgehend profitabel (bis {qty})",
        "Blueprint name copied: {name}": "Blueprint-Name kopiert: {name}",
        "applies \u2713": "gilt \u2713",
        " (+{n} more)": " (+{n} weitere)",
        "= total build cost": "= Baukosten gesamt",
        "No characters / client ID": "Keine Charaktere / Client-ID",
        "{label}: {cov}/{tot} items covered": "{label}: {cov}/{tot} Items abgedeckt",
        "Mfg. {mfg} \u00b7 React. {react}": "Fert. {mfg} \u00b7 Reakt. {react}",
        # emm327 Industry-Jobs-Seite
        "Industry jobs": "Industrie-Jobs",
        "INDUSTRY JOBS": "INDUSTRIE-JOBS",
        "All linked characters: busy and free job slots, and every running job with what it builds and how long it still takes. A finished job keeps its slot until you deliver it.":
            "Alle verlinkten Charaktere: belegte und freie Job-Slots und jeder laufende Job \u2013 was er baut und wie lange er noch braucht. Ein fertiger Job belegt seinen Slot, bis du ihn ablieferst.",
        "Reverse engineering": "Reverse Engineering",
        "Loading jobs failed.": "Laden der Jobs fehlgeschlagen.",
        "Loading jobs \u2026": "Lade Jobs \u2026",
        "ready to deliver \u2713": "fertig \u2013 abliefern \u2713",
        "paused": "pausiert",
        "ESI error: {e}": "ESI-Fehler: {e}",
        "no running jobs": "keine laufenden Jobs",
        "nothing ready to deliver": "nichts zum Abliefern",
        "Click on the name copies it.": "Klick auf den Namen kopiert ihn.",
        "Click on the name copies the blueprint name:":
            "Klick auf den Namen kopiert den Blaupausen-Namen:",
        "Click to show or hide the list of these jobs":
            "Klicken zeigt oder verbirgt die Liste dieser Jobs",
        "All done in {dauer} \u00b7 {wann}":
            "Alles fertig in {dauer} \u00b7 {wann}",
        "All done \u2713 \u2013 ready to deliver":
            "Alles fertig \u2713 \u2013 abliefern",
        "done in {dauer} \u00b7 {wann}":
            "fertig in {dauer} \u00b7 {wann}",
        "{n} job(s) without build plan":
            "{n} Job(s) ohne Bauplan",
        "Build plan: {name}":
            "Bauplan: {name}",
        "Account {n}":
            "Account {n}",
        "Ready":
            "Bereit",
        "Building {zeit}":
            "Im Bau {zeit}",
        "first: {d}":
            "zuerst: {d}",
        "Last linked or re-linked: {d}":
            "Zuletzt verlinkt oder neu verlinkt: {d}",
        "First linked: {d}. Whether it was re-linked after that was not recorded before this version \u2013 the date updates the next time you re-link.":
            "Zuerst verlinkt: {d}. Ob danach neu verlinkt wurde, hat Eve MoMa vor dieser Fassung nicht gemerkt \u2013 das Datum stimmt ab dem n\u00e4chsten Neu-Verlinken.",
        "{id} \u2013 not linked":
            "{id} \u2013 nicht verlinkt",
        "No account":
            "Kein Account",
        "{n} character(s)":
            "{n} Charakter(e)",
        "Which EVE account {name} belongs to. Characters of one account are listed together. CCP does not publish this, so you choose it once here.":
            "Zu welchem EVE-Account {name} geh\u00f6rt. Charaktere eines Accounts stehen zusammen. CCP ver\u00f6ffentlicht das nicht, deshalb w\u00e4hlst du es hier einmal.",
        "{n} of {m} runs of this line are DONE per ESI at {name} ({who}) - deliver them in game. The rest of the line is still open.":
            "{n} von {m} Runs dieser Zeile sind laut ESI bei {name} FERTIG ({who}) - im Spiel abliefern. Der Rest der Zeile ist noch offen.",
        "({n}/{m} runs ready to deliver)":
            "({n}/{m} Runs abholbereit)",
        "Mon": "Mo",
        "Tue": "Di",
        "Wed": "Mi",
        "Thu": "Do",
        "Fri": "Fr",
        "Sat": "Sa",
        "Sun": "So",
        "Mfg.": "Fert.",
        "React.": "Reakt.",
        "Science": "Science",
        "\u2713 {n} ready to deliver": "\u2713 {n} fertig \u2013 abliefern",
        "{n} job(s) \u00b7 {r} runs": "{n} Job(s) \u00b7 {r} Runs",
        # ---- Cockpit der Handels-Tabs (emm1687) ----
        "Cargo hold":
            "Frachtraum",
        "Transport cost":
            "Transportkosten",
        "Order depth":
            "Order-Tiefe",
        "as of {zeit}": "Stand {zeit}",
        "{name} (fixed assignment)": "{name} (fest zugewiesen)",
        # emm722: Multi-Hub-Einkauf Teil 2a
        "Multi-Hub": "Multi-Hub",
        "Third additional hub C, only counts while "
        "\u201eActivate Multi-Hub\u201c is on.":
            "Dritter zusaetzlicher Hub C, zaehlt nur solange "
            "\u201eMulti-Hub aktivieren\u201c an ist.",
        "Activate Multi-Hub": "Multi-Hub aktivieren",
        "ON: this plan buys from all hubs below (after a scan). "
        "OFF: only \u201eBuy from\u201c counts \u2013 pick a hub "
        "there to shop at ONE other hub, or leave it on "
        "\u201escanned hub only\u201c for the old behaviour. The "
        "chosen hubs stay saved.":
            "AN: dieser Bauplan kauft an allen Hubs unten (nach einem "
            "Scan). AUS: nur \u201eBuy from\u201c zaehlt \u2013 dort "
            "einen Hub waehlen, um an EINEM anderen Hub einzukaufen, "
            "oder auf \u201escanned hub only\u201c lassen fuer das "
            "alte Verhalten. Die gewaehlten Hubs bleiben gespeichert.",
        "Scan all hubs": "Alle Hubs scannen",
        "Scanning buy hubs \u2026": "Scanne Einkaufs-Hubs \u2026",
        # emm1226: Lade-Anzeige beim Umschalten von Multi-Hub
        "Recalculating with the new hub selection \u2026":
            "Rechne mit der neuen Hub-Auswahl \u2026",
        # emm1228: Charakter-Verteilung speichern / laden
        "Save characters": "Charaktere speichern",
        "Saves which character has which role (End, Comp, React, Inv, "
        "Copy) under a name of your choice. An existing name is "
        "overwritten.":
            "Speichert, welcher Charakter welche Rolle hat (End, Comp, "
            "React, Inv, Copy), unter einem Namen deiner Wahl. Ein "
            "vorhandener Name wird ueberschrieben.",
        "Loads a saved role distribution: the ticks are set and the run "
        "planner recalculates. Characters that are no longer linked are "
        "skipped.":
            "Laedt eine gespeicherte Rollen-Verteilung: die Haken werden "
            "gesetzt und der Run planner rechnet neu. Charaktere, die "
            "nicht mehr verknuepft sind, werden uebersprungen.",
        "Load characters \u2026": "Charaktere laden \u2026",
        "Deletes a saved character set (you choose which one).":
            "Loescht einen gespeicherten Charakter-Satz (du waehlst, "
            "welchen).",
        "Name of this character set:": "Name dieses Charakter-Satzes:",
        "Character set \u201e{name}\u201c saved.":
            "Charakter-Satz \u201e{name}\u201c gespeichert.",
        "Character set \u201e{name}\u201c loaded.":
            "Charakter-Satz \u201e{name}\u201c geladen.",
        "Delete character set": "Charakter-Satz loeschen",
        "Which character set?": "Welchen Charakter-Satz?",
        "Character set \u201e{name}\u201c deleted.":
            "Charakter-Satz \u201e{name}\u201c geloescht.",
        "Buy this plan's materials from up to three hubs: scan "
        "both order books, then each material comes "
        "depth-aware from the cheaper source (including that "
        "hub's own freight). Empty = buy everything at the "
        "scanned hub, as before.":
            "Kauft die Materialien dieses Bauplans an bis zu drei Hubs: "
            "beide Orderbuecher scannen, dann kommt jedes Material "
            "mengenbewusst aus der guenstigeren Quelle (inkl. hub-eigener "
            "Fracht). Leer = alles am gescannten Hub kaufen, wie bisher.",
        "This hub's own freight (ISK per m³) to the build site. It decides WHICH hub supplies a material (landed price comparison); with „Freight in decision“ on, it is also part of the calculated price.":
            'Die hub-eigene Fracht (ISK je m³) zum Bau-Ort. Sie entscheidet, WELCHER Hub ein Material liefert (Landepreis-Vergleich); mit „Fracht mitentscheiden“ steckt sie auch im gerechneten Preis.',
        "Fetches the CURRENT sell order ladders of the chosen buy "
        "hub(s) for this plan's materials (one request per item at an "
        "NPC hub; a player structure is read in one go). The plan then "
        "buys each material depth-aware from the cheaper source.":
            "Holt die AKTUELLEN Verkaufs-Orderleitern der gewaehlten "
            "Kauf-Hubs fuer die Materialien dieses Plans (ein Abruf je "
            "Item am NPC-Hub; eine Spielerstruktur wird an einem Stueck "
            "gelesen). Der Plan kauft danach jedes Material "
            "mengenbewusst aus der guenstigeren Quelle.",
        "No extra buy hub chosen \u2013 everything is bought "
        "at the scanned hub, as before.":
            "Kein zusaetzlicher Kauf-Hub gewaehlt \u2013 alles wird wie "
            "bisher am gescannten Hub gekauft.",
        "Buy hubs chosen but not scanned yet \u2013 the plan "
        "still calculates with the scanned hub. Press \u201e"
        "Scan all hubs\u201c.":
            "Kauf-Hubs gewaehlt, aber noch nicht gescannt \u2013 der "
            "Plan rechnet noch mit dem gescannten Hub. Druecke "
            "\u201eAlle Hubs scannen\u201c.",
        "prices from {hhmm}": "Preise von {hhmm}",
        "{n} item(s) only at the scanned hub":
            "{n} Position(en) nur am gescannten Hub",
        "{hub} not loadable: {err}":
            "{hub} nicht ladbar: {err}",
        "market too thin for {n} item(s) \u2013 the chosen "
        "hubs together do not cover the need":
            "Markt zu duenn fuer {n} Position(en) \u2013 die gewaehlten "
            "Hubs zusammen decken den Bedarf nicht",
        # emm723: Einkaufsliste je Hub
        "Copy: {hub}": "Kopieren: {hub}",
        # emm1643: Spalte "Buy at" in der Einkaufsliste des Bauplans
        "Buy at": "Kaufen in",
        "Where to buy this quantity \u2013 the same split as the \u201eCopy: \u2026\u201c buttons below: cheapest orders first, including the freight of each hub.":
            "Wo du diese Menge kaufst \u2013 dieselbe Aufteilung wie bei den Kn\u00f6pfen \u201eKopieren: \u2026\u201c unten: g\u00fcnstigste Orders zuerst, inklusive der Fracht je Hub.",
        "hubs not scanned": "Hubs nicht gescannt",
        "{hub}: {n} units, \u00d8 {p} ISK": "{hub}: {n} St\u00fcck, \u00d8 {p} ISK",
        "no order: {n}": "keine Order: {n}",
        "{n} units are not on offer at any of your buy hubs \u2013 they are only in the \u201eCopy ALL\u201c list.":
            "{n} St\u00fcck bietet keiner deiner Kauf-Hubs an \u2013 sie stehen nur in der Liste \u201eALLES kopieren\u201c.",
        "Not scanned, so not compared: {hubs}": "Nicht gescannt, also nicht verglichen: {hubs}",
        "Copy for Multibuy (sell orders)": "F\u00fcr Multibuy kopieren (Sell-Orders)",
        "Copy ALL for Multibuy (sell orders)": "ALLES f\u00fcr Multibuy kopieren (Sell-Orders)",
        "scanned hub": "gescannter Hub",
        "Calculated with the current prices and your stock as the build plan window last saw it ({when}). Open the plan to refresh the stock.":
            "Gerechnet mit den aktuellen Preisen und deinem Bestand, wie das Bauplan-Fenster ihn zuletzt sah ({when}). \u00d6ffne den Plan, um den Bestand zu erneuern.",
        " m\u00b3/trip":
            " m\u00b3/Fuhre",
        "Where it lies (Stock locations, last load):":
            "Wo es liegt (Lagerorte, letzter Abruf):",
        "\u2026 and {n} more location(s)":
            "\u2026 und {n} weitere(r) Ort(e)",
        "Plan is frozen \u2013 unfreeze it to change the invention.":
            "Plan ist eingefroren \u2013 zum \u00c4ndern der Invention erst auftauen.",
        # emm1232: Frist fuer Copying + Invention zusammen (ersetzt die drei
        # Texte der Regel je Blaupause aus emm1193)
        "As few jobs as possible: copying + invention together take {ci} "
        "and are done at least 12 h before the end products can start "
        "(in {d}).":
            "So wenige Jobs wie moeglich: Copying + Invention dauern "
            "zusammen {ci} und sind mindestens 12 h fertig, bevor die "
            "Endprodukte starten koennen (in {d}).",
        "Not enough science slots: copying + invention together take {ci}, "
        "the end products could start in {d} \u2013 spread as close to that "
        "as your slots allow.":
            "Zu wenige Science-Slots: Copying + Invention dauern zusammen "
            "{ci}, die Endprodukte koennten in {d} starten \u2013 so nah "
            "daran verteilt, wie deine Slots es zulassen.",
        "Auto build plan is calculating \u2026":
            "Auto build plan rechnet \u2026",
        "This can take a minute. The window does not respond until it is done.":
            "Das kann eine Minute dauern. Das Fenster reagiert erst wieder, wenn es fertig ist.",
        "Step 1 of 5: reprocessing":
            "Schritt 1 von 5: Reprocessing",
        "Step 2 of 5: production depth":
            "Schritt 2 von 5: Fertigungstiefe",
        "Step 3 of 5: decryptors":
            "Schritt 3 von 5: Decryptoren",
        "Step 4 of 5: invention jobs":
            "Schritt 4 von 5: Invention-Jobs",
        "Step 5 of 5: extra T1 copies":
            "Schritt 5 von 5: Zusatzkopien T1",
        "Finishing up \u2026":
            "Abschluss \u2026",
        "fast":
            "schnell",
        "long jobs":
            "lange Jobs",
        "Left = as fast as possible (many jobs at once).\nRight = long jobs: the same runs on fewer slots and fewer characters, the fastest characters first \u2013 fewer starts and fewer logins.\nThe end of the slider is reached when one job holds all runs of an item or the blueprint copies allow no more.":
            "Links = so schnell wie m\xf6glich (viele Jobs gleichzeitig).\nRechts = lange Jobs: dieselben Runs auf weniger Slots und weniger Charakteren, die schnellsten Charaktere zuerst \u2013 weniger Starts und weniger Umloggen.\nDas Ende des Reglers ist erreicht, wenn ein Job alle Runs eines Items h\xe4lt oder die Blaupausen-Kopien nicht mehr hergeben.",
        "No room here: this stage cannot run longer \u2013 one job already holds all runs, or the blueprint copies fix the number of jobs.":
            "Hier ist kein Spielraum: diese Stufe kann nicht l\xe4nger laufen \u2013 ein Job h\xe4lt schon alle Runs, oder die Blaupausen-Kopien legen die Zahl der Jobs fest.",
        "This plan is distributed with \u201eBuild in parallel\u201c \u2013 its distribution is fixed, the slider does not apply.":
            'Dieser Plan ist mit „Gleichzeitig bauen“ verteilt – seine Verteilung steht fest, der Regler gilt nicht.',
        "Remove from this list":
            "Aus dieser Liste entfernen",
        "{name} removed. To bring it back, unlink its structure under Structures and link it again.":
            "{name} entfernt. Zum Zur\u00fcckholen die Struktur unter Strukturen l\u00f6sen und neu verkn\u00fcpfen.",
        "{name} removed. Link it as a structure under Structures to bring it back.":
            "{name} entfernt. Zum Zur\u00fcckholen unter Strukturen als Struktur verkn\u00fcpfen.",
        "{n} removed location(s) are back in Stock locations (linked again).":
            "{n} entfernte(r) Ort(e) wieder in den Lagerorten (neu verkn\u00fcpft).",
        "Cargo per trip in m\u00b3 for the way BACK with the end products \u2013 it can differ from the way there (another ship or another freight service).\nEmpty (0) = same as the cargo hold of the way there.":
            "Frachtraum je Fuhre in m\u00b3 f\u00fcr den R\u00dcCKWEG mit den Endprodukten \u2013 er kann anders sein als auf dem Hinweg (anderes Schiff oder anderer Frachtdienst).\nLeer (0) = wie der Frachtraum des Hinwegs.",
        "End products:":
            "Endprodukte:",
        "\u2212 Freight end products":
            "\u2212 Fracht Endprodukte",
        "Freight end products":
            "Fracht Endprodukte",
        "ISK per m\u00b3 for hauling the BUILT end products back to your trade hub.\nMultiplied by their packaged volume. The load is split into trips of at most your cargo hold; a trip below the freight minimum costs the flat fee.\n0 = no return freight.":
            "ISK je m\u00b3 f\u00fcr den R\u00fccktransport der GEBAUTEN Endprodukte zu deinem Handelsplatz.\nMal ihrem gepackten Volumen. Die Ladung wird in Fuhren zu h\u00f6chstens deinem Frachtraum geteilt; eine Fuhre unter dem Fracht-Minimum kostet die Pauschale.\n0 = keine R\u00fcckfracht.",
        "ISK/m\u00b3 \u00d7 packaged volume of the built end products: {v} m\u00b3 in {n} trip(s). A trip below the freight minimum costs the flat fee. Bought end products do not count.":
            "ISK/m\u00b3 \u00d7 gepacktes Volumen der gebauten Endprodukte: {v} m\u00b3 in {n} Fuhre(n). Eine Fuhre unter dem Fracht-Minimum kostet die Pauschale. Gekaufte Endprodukte z\u00e4hlen nicht.",
        "Multi-Hub freight per hub:": "Multi-Hub-Fracht je Hub:",
        "{n} position(s) for {hub} copied \u2713":
            "{n} Position(en) fuer {hub} kopiert \u2713",
        "Nothing to buy at {hub}.": "Nichts bei {hub} zu kaufen.",
        " \u2013 NOT in any hub list (reason: column \u201eBuy at\u201c): {what}":
            " \u2013 steht in KEINER Hub-Liste (Grund: Spalte \u201eKaufen in\u201c): {what}",
        "(buy order)":
            "(Buy-Order)",
        "not known: {n}": "unbekannt: {n}",
        "No price data for this item from {hubs} \u2013 press \u201eScan all hubs\u201c again. Until then it is only in the \u201eCopy ALL\u201c list.":
            "Keine Preisdaten f\u00fcr dieses Item von {hubs} \u2013 dr\u00fccke noch einmal \u201eAlle Hubs scannen\u201c. Bis dahin steht es nur in der Liste \u201eALLES kopieren\u201c.",
        "freight minimum: {n}": "Mindestfracht: {n}",
        "On offer at {hubs}, but the plan leaves this hub out: its freight minimum costs more than it saves. {n} units are only in the \u201eCopy ALL\u201c list.":
            "Bei {hubs} im Angebot, aber der Plan l\u00e4sst diesen Hub aus: seine Mindestfracht kostet mehr, als er spart. {n} St\u00fcck stehen nur in der Liste \u201eALLES kopieren\u201c.",
        " \u2013 market too thin, NOT in any list: {what}":
            " \u2013 Markt zu duenn, steht in KEINER Liste: {what}",
        "This hub's share of the shopping list \u2013 from the "
        "scanned order ladders, depth-aware, including this "
        "hub's own freight.":
            "Der Anteil dieses Hubs an der Einkaufsliste \u2013 aus den "
            "gescannten Orderleitern, mengenbewusst, inkl. hub-eigener "
            "Fracht.",
        "Buy hubs not scanned yet \u2013 press \u201eScan "
        "all hubs\u201c in the Multi-Hub card first.":
            "Kauf-Hubs noch nicht gescannt \u2013 druecke zuerst "
            "\u201eAlle Hubs scannen\u201c in der "
            "Multi-Hub-Karte.",
        # emm725: Hub-Wechsel nach dem Scan / Items ohne ESI-Antwort
        "{hub} has no scanned prices yet \u2013 press "
        "\u201eScan all hubs\u201c in the Multi-Hub "
        "card first (nothing copied).":
            "{hub} hat noch keine gescannten Preise \u2013 druecke "
            "zuerst \u201eAlle Hubs scannen\u201c in der "
            "Multi-Hub-Karte (nichts kopiert).",
        "{hub}: not scanned yet \u2013 press \u201eScan "
        "all hubs\u201c":
            "{hub}: noch nicht gescannt \u2013 druecke "
            "\u201eAlle Hubs scannen\u201c",
        "{hub}: {n} item(s) without answer \u2013 scan "
        "again":
            "{hub}: {n} Position(en) ohne Antwort \u2013 erneut "
            "scannen",
        # emm731: Spalten-Titel + implizites Hub-A-Frachtfeld
        "Freight costs:": "Frachtkosten:",
        # emm733: "Wie kaufen?" je Hub (Sell-/Buy-Orders)
        "Sell orders": "Sell-Orders",
        "Buy orders": "Buy-Orders",
        "How to shop at this hub: \u201eSell orders\u201c buys "
        "instantly from the sell ladder (default). \u201eBuy "
        "orders\u201c means you place your own buy orders there "
        "\u2013 priced as best buy order plus your broker fee "
        "(fill time is up to the market).":
            "Wie an diesem Hub eingekauft wird: \u201eSell-Orders\u201c "
            "kauft sofort aus der Verkaufs-Leiter (Standard). "
            "\u201eBuy-Orders\u201c heisst, du stellst dort eigene "
            "Kauforders \u2013 gerechnet als beste Buy-Order plus deine "
            "Brokergebuehr (wie schnell sie fuellen, entscheidet der "
            "Markt).",
        "Buy-order fees": "Buy-Order-Gebuehren",
        "Broker fee for hubs set to \u201eBuy "
        "orders\u201c: their book price is best buy "
        "order x (1 + your broker fee at that hub). "
        "The fee is already PART of the material row "
        "- shown here, not deducted again.":
            "Brokergebuehr der Hubs auf \u201eBuy-Orders\u201c: ihr "
            "Buchpreis ist beste Buy-Order x (1 + deine Brokergebuehr an "
            "diesem Hub). Die Gebuehr steckt schon IN der Material-Zeile "
            "- hier nur ausgewiesen, nicht nochmal abgezogen.",
        # emm727: Struktur-Orderbuch zwingend frisch + Ladescreen
        "structure order book could not be "
        "refreshed \u2013 prices may be stale":
            "Struktur-Orderbuch liess sich nicht frisch laden \u2013 "
            "Preise womoeglich alt",
        # emm720: Bau-Strukturen je Bauplan
        "{name} (this plan)": "{name} (dieser Bauplan)",
        "this plan": "dieser Bauplan",
        "like Structures tab": "wie im Structures-Tab",
        "Build structures (this plan)": "Bau-Strukturen (dieser Bauplan)",
        "Saved structure for {stages} no longer exists or cannot "
        "do this stage \u2013 the Structures tab applies until you "
        "pick again.":
            "Gespeicherte Struktur f\u00fcr {stages} existiert nicht mehr "
            "oder kann diese Stufe nicht \u2013 es gilt der Structures-Tab, "
            "bis du neu w\u00e4hlst.",
        "Force THIS build plan onto other linked structures "
        "than the Structures tab chooses \u2013 per stage. Rig "
        "bonuses, system cost index, tax and role bonus all "
        "follow the choice. \u201elike Structures tab\u201c = no "
        "deviation for that stage.":
            "Zwingt DIESEN Bauplan auf andere verlinkte Strukturen als der "
            "Structures-Tab w\u00e4hlt \u2013 je Stufe. Rig-Boni, "
            "System-Kostenindex, Steuer und Rollenbonus folgen der Wahl. "
            "\u201ewie im Structures-Tab\u201c = keine Abweichung f\u00fcr "
            "diese Stufe.",
        "{n} copied \u2713": "{n} kopiert \u2713",
        "copied \u2713": "kopiert \u2713",
        "copied: {name}": "kopiert: {name}",
        "\u2212{v}% time": "\u2212{v}% Zeit",
        " (automatic)": " (automatisch)",
        "(example)": "(Beispiel)",
        "missing item(s)": "fehlende Position(en)",
        "manual/portfolio": "manuell/Portfolio",
        "Nothing to adjust \u2713": "Nichts nachzubessern \u2713",
        "{n} prices copied \u2713": "{n} Preise kopiert \u2713",
        "Nothing to process \u2713": "Nichts abzuarbeiten \u2713",
        "Nothing to copy": "Nichts zu kopieren",
        "{item} \u00b7 {days} days history \u00b7 \u00d8 {avg} \u00b7 \u03a3 volume {vol}":
            "{item} \u00b7 {days} Tage Historie \u00b7 \u00d8 {avg} \u00b7 \u03a3 Volumen {vol}",
        # Einzelne deutsche Woerter, die de_scan5 in zweiter Runde fand -
        # sie standen ohne t() direkt in einer Tabellenzelle oder Statuszeile.
        "{n} shown": "{n} sichtbar",
        "{n} ticked off": "{n} abgehakt",
        "{n} hits": "{n} Treffer",
        "Daily volume": "Tagesvolumen",
        "inventable": "erfindbar",
        "Build time": "Bauzeit",
        "Invention time": "Invention-Zeit",
        "Gold": "Gold",
        "Silver": "Silber",
        "Bronze": "Bronze",
        "{n} trip(s) \u00e0 ": "{n} Fahrt(en) \u00e0 ",
        # Zweite Runde (de_scan6, Variablen-Verfolgung): Texte, die erst
        # ueber eine lokale Variable in die Anzeige wandern.
        "assigned": "zugewiesen",
        "transactions.csv": "transaktionen.csv",
        "{n} runs in reserve": "{n} Runs Reserve",
        # Handsortierung der Bauplan-Karten (Nutzer-Wunsch 15.09.2026).
        "Arrange plans yourself": "Bauplaene selber anordnen",
        # HIER STAND DIE WARNUNG BEIM AUSSCHALTEN DER HANDSORTIERUNG.
        # RAUS (Nutzer, 15.09.2026): sie warnte davor, dass die eigene
        # Reihenfolge gleich umgeworfen wird - seit "Sort by progress" ein
        # eigener Knopf ist, passiert das nicht mehr.
        # Warnung vor dem New-Eden-Contract-Scan (Nutzer, 15.09.2026).
        "This searches the public contracts of ALL regions and then "
        "looks into every hit individually \u2013 that takes SEVERAL "
        "MINUTES (around five is normal).\n\nIt runs in the "
        "background, you can keep working. Start now?":
            "Das durchsucht die \u00f6ffentlichen Contracts ALLER Regionen und "
            "sieht danach in jeden Treffer einzeln hinein \u2013 das dauert "
            "MEHRERE MINUTEN (f\u00fcnf sind normal).\n\nEs l\u00e4uft im "
            "Hintergrund, du kannst weiterarbeiten. Jetzt starten?",
        # Anordnen-Modus und Automatik sind seit 15.09.2026 getrennt: der
        # Modus laesst nur noch ZIEHEN zu, zurueck zur Fortschritts-Folge
        # geht es allein ueber diesen Knopf.
        "Drag the cards into the order you want with the left mouse "
        "button held down; the wheel keeps scrolling, and the buttons on "
        "the cards keep working. Your order is kept – also after closing "
        "the program and after an update. Switching this off only stops "
        "the dragging; your order stays until you click „Sort by "
        "progress“.":
            "Zieh die Karten mit gedrückter linker Maustaste in die "
            "Reihenfolge, die du willst; das Mausrad scrollt weiter, und die "
            "Knöpfe auf den Karten funktionieren weiterhin. Deine "
            "Reihenfolge bleibt erhalten – auch nach dem Schließen und "
            "nach einem Update. Ausschalten beendet nur das Ziehen; deine "
            "Reihenfolge bleibt, bis du „Nach Fortschritt sortieren“ "
            "drückst.",
        "Sort by progress": "Nach Fortschritt sortieren",
        # Rueckfrage beim Verlassen der Einstellungsseite (Nutzer, 15.09.2026).
        "Unsaved settings": "Nicht gespeicherte Einstellungen",
        "You changed settings but did not save them.":
            "Du hast Einstellungen geändert und nicht gespeichert.",
        "Without saving they have no effect – the program keeps "
        "working with the old values.":
            "Ohne Speichern wirken sie nicht – das Programm rechnet weiter "
            "mit den alten Werten.",
        "Save and continue": "Speichern und weiter",
        "Discard changes": "Änderungen verwerfen",
        "Back to settings": "Zurück zu den Einstellungen",
        "Sorts the cards by progress again: frozen plans on top, the "
        "furthest along first, then plans still in the making, finished "
        "ones at the bottom. Your own "
        "order stays saved – drag a card again and it applies once more.":
            "Sortiert die Karten wieder nach Fortschritt: eingefrorene "
            "Pläne oben, der am weitesten gebaute zuerst, dann Pläne in "
            "Arbeit, fertige "
            "unten. Deine eigene Reihenfolge bleibt gespeichert – zieh "
            "eine Karte, dann gilt sie wieder.",
        "No progress known yet \u2013 it is read from EVE when this page opens. Try again in a moment.":
            "Noch kein Fortschritt bekannt \u2013 er wird aus EVE gelesen, wenn die Seite aufgeht. Versuch es gleich noch einmal.",
        # Der sichtbare Contract-Knopf im Bauplan (Nutzer-Wunsch 15.09.2026).
        "Load contract prices": "Contract-Preise laden",
        "Blueprint": "Blaupause",
        "Capital ships": "Capital-Schiffe",
        "Click a station or structure to see what is lying there.": "Klick auf eine Station oder Struktur und du siehst, was dort liegt.",
        "Colours": "Farben",
        "DOCTRINES": "DOKTRINEN",
        "SCANNER": "SCANNER",
        "Everything your linked characters own, one card per character.": "Alles, was deine verlinkten Charaktere besitzen, eine Karte je Charakter.",
        "Reads the assets from EVE again.": "Liest die Assets neu aus EVE.",
        "Structure per activity": "Struktur je Aktivität",
        "Type an item name: only characters and places that hold it stay visible.": "Itemname tippen: nur Charaktere und Orte, die es haben, bleiben sichtbar.",
        "You own it": "Gehört dir",
        "What the colours in the list mean. Click one to show only those rows, click again to go back.": "Was die Farben in der Liste bedeuten. Klick auf eine zeigt nur diese Zeilen, noch ein Klick geht zurück.",
        "You can invent it (T2)": "Kannst du erfinden (T2)",
        "You do not own it": "Hast du nicht",
        "Original, no limit": "Original, unbegrenzt",
        "Copies, runs together": "Kopien, Runs zusammen",
        "Profit, margin, ISK/h": "Gewinn, Marge, ISK/h",
        "Building earns money": "Bauen bringt Gewinn",
        "Building loses money": "Bauen macht Verlust",
        "Nobody sells it at the sell hub": "Niemand bietet es am Verkaufs-Hub an",
        "No prices yet": "Noch keine Preise",
        "Thin market, under {n} a day": "Kleiner Markt, unter {n} am Tag",
        "Not traded for 30 days": "30 Tage nicht gehandelt",
        "No market history": "Kein Markt-Verlauf",
        "There is no market price for this item \u2013 capitals are hardly "
        "ever sold through sell orders. This takes the median of the "
        "public New Eden contracts. The saved scan is used first; only "
        "an item that is missing from it is fetched fresh.":
            "F\u00fcr dieses Item gibt es keinen Marktpreis \u2013 Capitals werden "
            "kaum \u00fcber Sell-Orders verkauft. Das hier nimmt den Median der "
            "\u00f6ffentlichen New-Eden-Contracts. Zuerst gilt der gespeicherte "
            "Scan; nur ein Item, das darin fehlt, wird frisch geholt.",
        # Multi-Bauplan / Buendel (1.0.9, mw_multi_bauplan.py).
        "Multi build plan": "Multi-Bauplan",
        "Multi: {names}": "Multi: {names}",
        "Bundle:": "B\u00fcndel:",
        "{n} being built": "{n} im Bau",
        "{n} single plan(s) unfrozen / released \u2013 build and buy through "
        "the multi build plan from now on.":
            "{n} Einzelplan/-pl\u00e4ne aufgetaut / freigegeben \u2013 ab jetzt "
            "\u00fcber den Multi-Bauplan bauen und einkaufen.",
        # Vergleich allein / im Buendel in der Endprodukte-Karte (26.09.2026).
        # Invention-Tab je Ende (26.09.2026).
        # Endprodukt an einen Plan haengen (26.09.2026).
        "\u2026 or take a saved build plan (open, not reserved):":
            "\u2026 oder einen gespeicherten Bauplan \u00fcbernehmen (offen, nicht "
            "reserviert):",
        "(none \u2013 use the search above)":
            "(keiner \u2013 Suche oben benutzen)",
        "Add to multi build plan":
            "Zum Multi-Bauplan hinzuf\u00fcgen",
        "Add end product":
            "Endprodukt hinzuf\u00fcgen",
        "Add":
            "Hinzuf\u00fcgen",
        "Add build plan": "Bauplan hinzuf\u00fcgen",
        "Open the multi build plan \u201e{plan}\u201c now?":
            "Multi-Bauplan \u201e{plan}\u201c jetzt \u00f6ffnen?",
        "How many of each?":
            "Wie viele jeweils?",
        "New multi build plan":
            "Neuer Multi-Bauplan",
        "Select at least two different items for a multi build plan.":
            "F\u00fcr einen Multi-Bauplan mindestens zwei verschiedene Items markieren.",
        "Multi build plan with {n} end products opened \u2013 save it to keep it.":
            "Multi-Bauplan mit {n} Endprodukten ge\u00f6ffnet \u2013 speichern, um ihn zu behalten.",
        "{n} end products added to \u201e{plan}\u201c.":
            "{n} Endprodukte zu \u201e{plan}\u201c hinzugef\u00fcgt.",
        "Add build plan\u2026":
            "Bauplan hinzuf\u00fcgen\u2026",
        "(reserved or completed)":
            "(reserviert oder abgeschlossen)",
        "(part of a multi build plan)":
            "(Teil eines Multi-Bauplans)",
        "New multi build plan from selection ({n})":
            "Neuer Multi-Bauplan aus Auswahl ({n})",
        "Add {n} selected to multi build plan":
            "{n} markierte zum Multi-Bauplan hinzuf\u00fcgen",
        "Add another build plan (an item or a saved plan) to this one \u2013 a "
        "single plan becomes a bundle, shared intermediates are built once. "
        "A saved plan that is frozen, reserved or completed stays as it is "
        "\u2013 the addition goes into a new copy.":
            "Einen weiteren Bauplan (ein Item oder einen gespeicherten Plan) an "
            "diesen h\u00e4ngen \u2013 ein Einzelplan wird damit zum B\u00fcndel, "
            "gemeinsame Zwischenprodukte werden einmal gebaut. Ein gespeicherter "
            "Plan, der eingefroren, reserviert oder abgeschlossen ist, bleibt, wie "
            "er ist \u2013 die Erg\u00e4nzung kommt in eine neue Kopie.",
        "{name} (copy)":
            "{name} (Kopie)",
        "Added to a copy of \u201e{plan}\u201c \u2013 the saved plan stays unchanged. "
        "New plan: \u201e{neu}\u201c.":
            "In eine Kopie von \u201e{plan}\u201c aufgenommen \u2013 der gespeicherte Plan "
            "bleibt unver\u00e4ndert. Neuer Plan: \u201e{neu}\u201c.",
        "\u201e{name}\u201c \u00d7 {n} added to a copy of \u201e{plan}\u201c \u2013 the saved "
        "plan stays unchanged. Save the copy to keep it.":
            "\u201e{name}\u201c \u00d7 {n} in eine Kopie von \u201e{plan}\u201c aufgenommen "
            "\u2013 der gespeicherte Plan bleibt unver\u00e4ndert. Zum Behalten die "
            "Kopie speichern.",
        "\u201e{name}\u201c \u00d7 {n} added \u2013 save the plan to keep it.":
            "\u201e{name}\u201c \u00d7 {n} hinzugef\u00fcgt \u2013 zum Behalten den Plan speichern.",
        "\u201e{name}\u201c \u00d7 {n} added to \u201e{plan}\u201c \u2013 it is a bundle now.":
            "\u201e{name}\u201c \u00d7 {n} zu \u201e{plan}\u201c hinzugef\u00fcgt \u2013 ab jetzt "
            "ein B\u00fcndel.",
        "bundle, {n} end products":
            "B\u00fcndel, {n} Endprodukte",
        "(no saved build plan yet)":
            "(noch kein gespeicherter Bauplan)",
        # Endprodukt aus dem offenen Buendel nehmen (26.09.2026).
        "Remove from bundle":
            "Aus dem B\u00fcndel nehmen",
        # emm1015: Blueprints-Reiter rechnet mit den offenen Runs.
        "{rest} of {plan}":
            "{rest} von {plan}",
        "Planned: {plan} runs. Already built or running: {done}. "
        "Still open: {rest} \u2013 blueprints are only needed for "
        "the open runs.":
            "Geplant: {plan} Runs. Schon gebaut oder im Bau: {done}. "
            "Noch offen: {rest} \u2013 Blaupausen braucht es nur f\u00fcr die "
            "offenen Runs.",
        "all runs built \u2713 \u2013 no blueprint needed":
            "alle Runs gebaut \u2713 \u2013 keine Blaupause n\u00f6tig",
        # emm1008: Aufklapp-Knopf im Doctrines-Reiter.
        "Buildplan/Shopping":
            "Bauplan/Einkauf",
        "Select":
            "Auswahl",
        # emm1006: Gebuehr einer Spielerstruktur im Bauplan.
        "Broker":
            "Broker",
        "Only for player structures: the owner sets the broker fee and "
        "the game does not report it. Read it in the game\u2019s sell "
        "window of that structure (duration NOT \u201eImmediate\u201c), type "
        "it in and press Enter \u2013 it is remembered for this structure. "
        "The fixed SCC surcharge is added by itself. Empty = not set: "
        "the fee of your sell character applies. NPC hubs are "
        "calculated from skills and standings.":
            "Nur f\u00fcr Spielerstrukturen: die Broker-Geb\u00fchr legt der Besitzer "
            "fest, das Spiel meldet sie nicht. Im Verkaufsfenster dieser "
            "Struktur ablesen (Dauer NICHT \u201eImmediate\u201c), eintippen und "
            "Enter dr\u00fccken \u2013 sie wird f\u00fcr diese Struktur gemerkt. Der feste "
            "SCC-Zuschlag kommt von selbst dazu. Leer = nicht gesetzt: es "
            "gilt die Geb\u00fchr deines Verkaufscharakters. NPC-Hubs werden aus "
            "Skills und Standings gerechnet.",
        "+ SCC {pct} %":
            "+ SCC {pct} %",
        # emm1004: kein Angebot am Verkaufsort (My Blueprints).
        "no offer":
            "kein Angebot",
        "No sell order for this item at {hub} \u2013 without a "
        "price there is no profit to calculate. You would be "
        "the only seller; the Jita column gives a guide "
        "price.":
            "F\u00fcr dieses Item gibt es in {hub} keine Sell-Order \u2013 ohne Preis "
            "l\u00e4sst sich kein Gewinn rechnen. Du w\u00e4rst dort der einzige "
            "Anbieter; die Jita-Spalte gibt einen Richtpreis.",
        " \u00b7 {n} without an offer at {hub}":
            " \u00b7 {n} ohne Angebot in {hub}",
        # emm1001: Endprodukte ohne Blaupause aus dem Buendel nehmen.
        "Remove end products without blueprint":
            "Endprodukte ohne Blaupause entfernen",
        "Takes every end product out of this bundle whose blueprint you "
        "do not own \u2013 for T2 the T1 original for the invention \u2013 or "
        "that needs a part you build without owning its blueprint. Bought "
        "end products and bought parts do not count. Uses the status of the Blueprints tab; you are "
        "asked before anything is removed.":
            "Nimmt jedes Endprodukt aus dem B\u00fcndel, dessen Blaupause du nicht "
            "besitzt \u2013 bei T2 das T1-Original f\u00fcr die Invention \u2013 oder "
            "das ein Bauteil braucht, das du ohne eigene Blaupause bauen "
            "m\u00fcsstest. Gekaufte Endprodukte und Teile z\u00e4hlen nicht. Nutzt den Status aus dem Reiter Blueprints; "
            "vor dem Entfernen wird gefragt.",
        "{n} end product(s) with a missing blueprint (in "
        "brackets: the part you have no blueprint for):\n"
        "{liste}":
            "{n} Endprodukt(e) mit fehlender Blaupause (in Klammern: das "
            "Bauteil, f\u00fcr das du keine Blaupause hast):\n{liste}",
        "{n} unclear \u2013 the blueprint ownership could not be read "
        "for every owner (see the Blueprints tab):\n{liste}":
            "{n} unklar \u2013 der Blaupausen-Besitz lie\u00df sich nicht f\u00fcr jeden "
            "Besitzer lesen (siehe Reiter Blueprints):\n{liste}",
        "Remove {n}":
            "{n} entfernen",
        "Remove the unclear ones too ({n})":
            "Auch die unklaren entfernen ({n})",
        "The plan is frozen \u2013 remove end products one "
        "by one with the red X.":
            "Der Plan ist eingefroren \u2013 Endprodukte einzeln mit dem roten X "
            "entfernen.",
        "Blueprint ownership is not loaded yet \u2013 press "
        "\u201eLoad everything from ESI\u201c under Tools first.":
            "Der Blaupausen-Besitz ist noch nicht geladen \u2013 zuerst unter Tools "
            "\u201eAlles aus ESI laden\u201c dr\u00fccken.",
        "You own every blueprint this bundle needs "
        "\u2013 nothing to remove.":
            "Du hast alle Blaupausen f\u00fcr dieses B\u00fcndel \u2013 nichts zu entfernen.",
        "At least two end products must remain \u2013 "
        "nothing removed.":
            "Mindestens zwei Endprodukte m\u00fcssen bleiben \u2013 nichts entfernt.",
        "{n} end product(s) without blueprint removed from the "
        "bundle.":
            "{n} Endprodukt(e) ohne Blaupause aus dem B\u00fcndel entfernt.",
        # emm998: Verkaufs-Hub fuer My Blueprints / Scanner.
        "Same as the hub above":
            "Wie der Hub oben",
        "Materials are always bought at the hub at the top (its last "
        "market scan). The product is sold at THIS hub \u2013 priced from "
        "that hub\u2019s last stored market scan. No stored scan: select "
        "it as the hub at the top once and run \u201eMarket scan\u201c.":
            'Materialien werden immer am Hub oben eingekauft (dessen letzter Market scan). Verkauft wird das Produkt an DIESEM Hub – bepreist aus dessen letztem gespeicherten Market scan. Kein Scan gespeichert: den Hub einmal oben wählen und „Markt-Scan“ drücken.',
        "Sell hub changed \u2013 press \u201eFind blueprints\u201c again.":
            "Verkaufs-Hub ge\u00e4ndert \u2013 \u201eBlaupausen suchen\u201c erneut dr\u00fccken.",
        "\u26a0 No market scan stored for the sell hub {hub}. Select "
        "it as the hub at the top once and run \u201eMarket scan\u201c "
        "\u2013 or set \u201eSell in\u201c back.":
            '⚠ Für den Verkaufs-Hub {hub} ist kein Market scan gespeichert. Den Hub einmal oben wählen und „Markt-Scan“ drücken – oder „Verkauf in“ zurückstellen.',
        " \u00b7 sells in {hub}":
            " \u00b7 Verkauf in {hub}",
        # emm991: Zieh-Griff unter der Endprodukte-Tabelle.
        "Drag down to show more end products without scrolling, drag up "
        "for fewer. Double-click: back to the default height.":
            "Nach unten ziehen zeigt mehr Endprodukte ohne Scrollen, nach oben "
            "weniger. Doppelklick: zur\u00fcck zur Standardh\u00f6he.",
        "Remove this end product from the bundle. The window reopens with "
        "the remaining ones; save the plan to keep it.":
            "Dieses Endprodukt aus dem B\u00fcndel nehmen. Das Fenster \u00f6ffnet "
            "sich mit den \u00fcbrigen neu; zum Behalten den Plan speichern.",
        "A bundle needs at least two end products \u2013 use \u201eEdit\u201c in My "
        "build plans to dissolve it.":
            "Ein B\u00fcndel braucht mindestens zwei Endprodukte \u2013 zum "
            "Aufl\u00f6sen \u201eBearbeiten\u201c in Meine Baupl\u00e4ne.",
        "Remove \u201e{name}\u201c from this bundle?\n\nNothing is saved until you "
        "click \u201eSave build plan\u201c.":
            "\u201e{name}\u201c aus diesem B\u00fcndel nehmen?\n\nGespeichert wird erst "
            "mit \u201eBauplan speichern\u201c.",
        "\u201e{name}\u201c removed from the bundle and saved.":
            "\u201e{name}\u201c aus dem B\u00fcndel entfernt und gespeichert.",
        "\u201e{name}\u201c removed from the bundle \u2013 save the plan to keep it.":
            "\u201e{name}\u201c aus dem B\u00fcndel genommen \u2013 zum Behalten den "
            "Plan speichern.",
        # Blaupausen im Industrie-Job (26.09.2026).
        "{n} (+{j} in job)":
            "{n} (+{j} im Job)",
        "Not available \u2013 in an industry job:":
            "Nicht verf\u00fcgbar \u2013 in einem Industrie-Job:",
        "{activity} until {end}":
            "{activity} bis {end}",
        "TE research":
            "TE-Forschung",
        "ME research":
            "ME-Forschung",
        "Copying":
            "Kopieren",
        "Job":
            "Job",
        # emm507: Blaupause im laufenden Job (Blueprints-Reiter des Bauplans)
        "Research":
            "Forschung",
        "{n} in job":
            "{n} im Job",
        "in a job right now ({act}) – yours, free again when it "
        "finishes":
            "läuft gerade im Job ({act}) – gehört dir, wieder "
            "frei wenn er endet",
        "in a job right now":
            "läuft gerade im Job",
        # emm508: Ort im Besitz-Tooltip, nur wenn nicht an einer
        # Bau-Struktur dieses Plans
        "at: {ort} – NOT a build structure of this plan":
            "liegt an: {ort} – KEINE Bau-Struktur dieses Plans",
        "location unknown (#{id} – container or foreign station; "
        "in game: Personal Assets → Search)":
            "Ort unbekannt (#{id} – Container oder fremde Station; "
            "ingame: Personal Assets → Suche)",
        "Blueprints that are in an industry job right now (research, copy, "
        "invention, manufacturing) are shown as \u201ein job\u201c and do not "
        "count as available \u2013 neither here nor in the build plan.":
            "Blaupausen, die gerade in einem Industrie-Job stecken (Forschung, "
            "Kopie, Invention, Fertigung), stehen als \u201eim Job\u201c da und "
            "z\u00e4hlen nicht als verf\u00fcgbar \u2013 weder hier noch im Bauplan.",
        "{n} of them are built by this plan itself \u2013 nothing to buy, the "
        "open runs are in the run planner.":
            "{n} davon baut dieser Plan selbst \u2013 nichts zu kaufen, die "
            "offenen Runs stehen im Runplaner.",
        "{n} end product(s) belong to this bundle \u2013 show or hide them":
            "{n} Endprodukt(e) geh\u00f6ren zu diesem B\u00fcndel \u2013 ein- oder ausblenden",
        "{n} build plans": "{n} Baupl\u00e4ne",
        "Profit/unit, net": "Gewinn/Stk, netto",
        "Rigs": "Rigs",
        "Freeze build plan?": "Bauplan einfrieren?",
        "Suggest end products for this plan": "Endprodukte f\u00fcr diesen Plan vorschlagen",
        "Profitable end products of the same tech level from your blueprints "
        "whose margin is at least that of this plan \u2013 sorted by shared "
        "materials. Right-click adds them to this plan.":
            "Lohnende Endprodukte derselben Tech-Stufe aus deinen Blaupausen, deren "
            "Marge mindestens so hoch ist wie die dieses Plans \u2013 sortiert nach "
            "gemeinsamen Materialien. Rechtsklick f\u00fcgt sie diesem Plan hinzu.",
        "OK": "OK",
        "Skills":
            "Skills",
        "Skills for this build plan":
            "Skills f\u00fcr diesen Bauplan",
        "Needed":
            "N\u00f6tig",
        "Used for":
            "Gebraucht f\u00fcr",
        "All skills a character needs to start the jobs of this build plan, with the level of every character \u2013 red where a character is still at level 0.":
            "Alle Skills, die ein Charakter braucht, um die Jobs dieses Bauplans zu starten, mit der Stufe jedes Charakters \u2013 rot, wo ein Charakter noch auf Stufe 0 steht.",
        "No skill requirements in the recipe data yet \u2013 press \u201eLoad SDE\u201c once, then open this window again.":
            "Die Rezeptdaten enthalten noch keine Skill-Anforderungen \u2013 einmal \u201eSDE laden\u201c dr\u00fccken, dann dieses Fenster neu \u00f6ffnen.",
        "This plan needs no skills beyond the basics.":
            "Dieser Plan braucht keine Skills \u00fcber die Grundlagen hinaus.",
        "Minimum skills to START the jobs of this plan. Red = level 0, yellow = below the minimum, green = enough, \u201e\u2013\u201c = no skills loaded for this character. Click a column header to sort.":
            "Mindest-Skills, um die Jobs dieses Plans zu STARTEN. Rot = Stufe 0, Gelb = unter dem Minimum, Gr\u00fcn = reicht, \u201e\u2013\u201c = f\u00fcr diesen Charakter sind keine Skills geladen. Klick auf einen Spaltenkopf sortiert.",
        "{n} item(s): no ticked character has the required skills (Tools \u2192 Skills)":
            "{n} Item(s): kein angekreuzter Charakter hat die n\u00f6tigen Skills (Tools \u2192 Skills)",
        "New in this version: press \u201eLoad SDE\u201c once (~140 MB). After that the Run planner gives jobs only to characters with the required skills, and Tools \u2192 Skills in the build plan works.":
            "Neu in dieser Version: einmal \u201eSDE laden\u201c dr\u00fccken (~140 MB). Danach gibt der Runplaner Jobs nur noch Charakteren mit den n\u00f6tigen Skills, und Tools \u2192 Skills im Bauplan funktioniert.",
        "ESI is not answering \u2013 working with the stored data. Next try in {n} s.":
            "ESI antwortet nicht \u2013 es wird mit den gespeicherten Daten gearbeitet. N\u00e4chster Versuch in {n} s.",
        "Skills could not be loaded for: {names} \u2013 their previous values stay. Try again later; if it keeps failing, re-link the character.":
            "Skills konnten nicht geladen werden f\u00fcr: {names} \u2013 ihre bisherigen Werte bleiben. Sp\u00e4ter erneut versuchen; scheitert es weiter, den Charakter neu verkn\u00fcpfen.",
        "Corp hangar {name} (no Director role \u2013 ignored: you keep no blueprints there)":
            "Corp-Hangar {name} (keine Director-Rolle \u2013 abgew\u00e4hlt: dort liegen keine Blaupausen von dir)",
        "I keep no blueprints there":
            "Dort habe ich keine Blaupausen",
        "EVE only shows a corporation hangar to Directors, so MoMa cannot look into {names}. Click if none of your blueprints are kept there: the list then shows what is really missing and \u201eBuy Missing Blueprints\u201c works. Click again to take it back.":
            'EVE zeigt einen Corp-Hangar nur Directors, MoMa kann in {names} also nicht nachsehen. Klick, wenn dort keine deiner Blaupausen liegen: die Liste zeigt dann, was wirklich fehlt, und „Fehlende Blueprints kaufen“ funktioniert. Erneuter Klick nimmt es zurück.',
        "Count that corp hangar again":
            "Diesen Corp-Hangar wieder mitz\u00e4hlen",
        "You said you keep no blueprints in {names}. Click to treat that hangar as unknown again.":
            "Du hast gesagt, in {names} liegen keine Blaupausen von dir. Klick, um diesen Hangar wieder als unbekannt zu behandeln.",
        " take {w} longer than everything before the end products \u2013 the end products wait for the T2 copies (included in the total)":
            " dauern {w} l\u00e4nger als alles vor den Endprodukten \u2013 die Endprodukte warten auf die T2-Kopien (in der Gesamtzeit enthalten)",
        " run alongside \u2013 done before the end products start, so they add no time":
            " laufen nebenher \u2013 fertig, bevor die Endprodukte starten, kosten also keine Zeit",
        " \u2013 incl. {w} waiting for copying + invention":
            " \u2013 inkl. {w} Warten auf Kopieren + Invention",
        "Auto build plan":
            "Auto-Bauplan",
        "Auto build plan \u2026":
            "Auto-Bauplan \u2026",
        "Auto build plan: most profit":
            "Auto-Bauplan: meister Gewinn",
        "Auto build plan: fastest that still pays":
            "Auto-Bauplan: am schnellsten, das sich noch lohnt",
        "Sets the whole plan for the highest profit: compressed ore on, unrefined reactions off, the production depth with the most profit (every depth is calculated once), the most profitable decryptor for every blueprint, invention jobs spread over your science slots. Your characters, quantities, structures and freight are not touched.":
            "Stellt den ganzen Plan auf den h\u00f6chsten Gewinn: Compressed Ore an, Unrefined Reactions aus, die Fertigungstiefe mit dem meisten Gewinn (jede Stufe wird einmal gerechnet), der gewinnst\u00e4rkste Decryptor je Blaupause, Invention-Jobs auf deine Science-Slots verteilt. Deine Charaktere, Mengen, Strukturen und die Fracht werden nicht angefasst.",
        "Sets the whole plan for the shortest build time that still reaches your target margin (Settings): compressed ore on, unrefined reactions off, the fastest production depth above that margin, the decryptors that really build fastest, jobs spread over your science slots. If no depth reaches the margin, the most profitable one is taken. Your characters, quantities, structures and freight are not touched.":
            "Stellt den ganzen Plan auf die k\u00fcrzeste Bauzeit, die deine Ziel-Marge (Einstellungen) noch erreicht: Compressed Ore an, Unrefined Reactions aus, die schnellste Fertigungstiefe \u00fcber dieser Marge, die Decryptoren, mit denen du wirklich am schnellsten baust, Jobs auf deine Science-Slots verteilt. Erreicht keine Stufe die Marge, wird die gewinnst\u00e4rkste genommen. Deine Charaktere, Mengen, Strukturen und die Fracht werden nicht angefasst.",
        "Sets up the whole build plan in one go \u2013 production depth, reprocessing, decryptors and invention jobs. Pick the goal. Your characters are never changed.":
            "Stellt den ganzen Bauplan in einem Zug ein \u2013 Fertigungstiefe, Reprocessing, Decryptoren und Invention-Jobs. W\u00e4hle das Ziel. Deine Charaktere werden nie ver\u00e4ndert.",
        "Plan frozen \u2013 unfreeze it first, then Auto build plan can set it up.":
            "Plan eingefroren \u2013 erst auftauen, dann kann der Auto-Bauplan ihn einstellen.",
        "{name}: no sell price \u2013 not rated":
            "{name}: kein Verkaufspreis \u2013 nicht bewertet",
        "{name}: profit {p} \u00b7 margin {m} % \u00b7 build time {z}":
            "{name}: Gewinn {p} \u00b7 Marge {m} % \u00b7 Bauzeit {z}",
        "Fastest way that still pays (margin at least {g} %)":
            "Schnellster Weg, der sich noch lohnt (Marge mindestens {g} %)",
        "Most profit":
            "Meister Gewinn",
        "No sell price \u2013 the production depth was not changed.":
            "Kein Verkaufspreis \u2013 die Fertigungstiefe wurde nicht ge\u00e4ndert.",
        "Production depth set to: {name}":
            "Fertigungstiefe gestellt auf: {name}",
        "No depth reaches your target margin of {g} % \u2013 the most profitable one was taken.":
            "Keine Stufe erreicht deine Ziel-Marge von {g} % \u2013 die gewinnst\u00e4rkste wurde genommen.",
        "Compressed ore: on \u00b7 Unrefined reactions: off":
            "Compressed Ore: an \u00b7 Unrefined Reactions: aus",
        "Decryptors: most profit (the faster ones were not faster or dropped the margin below your target)":
            "Decryptoren: meister Gewinn (die schnelleren waren nicht schneller oder dr\u00fcckten die Marge unter dein Ziel)",
        "Decryptors: fewest build slots (about as fast, far fewer rounds to restart)":
            "Decryptoren: wenigste Bauslots (etwa gleich schnell, viel weniger Runden neu zu starten)",
        "Decryptors: fastest build":
            "Decryptoren: schnellster Bau",
        "just back from a job ({act}) \u2013 yours; EVE's blueprint list is up to an hour behind":
            "gerade aus einem Job zur\u00fcck ({act}) \u2013 geh\u00f6rt dir; EVEs Blaupausen-Liste hinkt bis zu einer Stunde nach",
        "Yours. The job was delivered within the last hour, and EVE's blueprint list (updated at most once an hour) does not show the original in your hangar yet. Nothing to do \u2013 reload the blueprints later.":
            "Geh\u00f6rt dir. Der Job wurde in der letzten Stunde abgeliefert, und EVEs Blaupausen-Liste (h\u00f6chstens einmal je Stunde neu) zeigt das Original noch nicht wieder in deinem Hangar. Nichts zu tun \u2013 lade die Blaupausen sp\u00e4ter neu.",
        "\u2139 Your T1 original just came back from a job \u2013 EVE's blueprint list is up to an hour behind.":
            "\u2139 Dein T1-Original ist gerade aus einem Job zur\u00fcck \u2013 EVEs Blaupausen-Liste hinkt bis zu einer Stunde nach.",
        "{n} back from job":
            "{n} aus Job zur\u00fcck",
        "Compare decryptor settings":
            "Decryptor-Einstellungen vergleichen",
        "Sets the four decryptor settings one after the other, reads profit, build time, T2 jobs and invention attempts of this plan each time and shows them side by side. Nothing stays changed until you pick a row. Takes a moment on large plans. Cards with \u201eOwn T2 BPC\u201c are left out.":
            "Stellt die vier Decryptor-Einstellungen nacheinander ein, liest jedes Mal Gewinn, Bauzeit, T2-Jobs und Invention-Versuche dieses Plans ab und zeigt sie nebeneinander. Ge\u00e4ndert bleibt nichts, bis du eine Zeile w\u00e4hlst. Dauert bei gro\u00dfen Pl\u00e4nen einen Moment. Karten mit \u201eEigene T2-BPC\u201c bleiben aus.",
        "Decryptor settings compared":
            "Decryptor-Einstellungen im Vergleich",
        "What each decryptor setting means for this plan":
            "Was jede Decryptor-Einstellung f\u00fcr diesen Plan bedeutet",
        "What is set now":
            "Was jetzt eingestellt ist",
        "T2 jobs = invented copies you build from, one job each \u2013 fewer jobs mean fewer restarts. Every row was really set and read from the plan; decryptor prices are part of the profit.":
            "T2-Jobs = erfundene Kopien, aus denen du baust, je ein Job \u2013 weniger Jobs hei\u00dft seltener neu starten. Jede Zeile wurde wirklich eingestellt und am Plan abgelesen; die Decryptor-Preise stecken im Gewinn.",
        "Use selected setting":
            "Gew\u00e4hlte Einstellung \u00fcbernehmen",
        "Decryptor setting applied: {wahl}.":
            "Decryptor-Einstellung \u00fcbernommen: {wahl}.",
        "Setting":
            "Einstellung",
        "T2 jobs":
            "T2-Jobs",
        "Invention attempts":
            "Invention-Versuche",
        "Decryptors: most profit":
            "Decryptoren: meister Gewinn",
        "Auto build plan: most profit, fewest restarts":
            "Auto-Bauplan: meister Gewinn, seltenstes Neustarten",
        "Like \u201emost profit\u201c, but for players who cannot restart jobs every few hours: every blueprint gets the decryptor that needs the FEWEST T2 copies for your quantity (usually the most runs per copy; where that saves no job, the cheapest one), so one job builds as many end products as possible. The production depth with the most profit is then picked WITH these decryptors. They lower the success chance \u2013 more invention attempts and datacores, so less profit than \u201emost profit\u201c; the result window shows how much. Your characters, quantities, structures and freight are not touched.":
            "Wie \u201emeister Gewinn\u201c, aber f\u00fcr Spieler, die nicht alle paar Stunden Jobs neu starten k\u00f6nnen: jede Blaupause bekommt den Decryptor, der f\u00fcr deine Menge die WENIGSTEN T2-Kopien braucht (meist die meisten Runs je Kopie; wo das keinen Job spart, der g\u00fcnstigste), ein Job baut also so viele Endprodukte wie m\u00f6glich. Die Fertigungstiefe mit dem meisten Gewinn wird dann MIT diesen Decryptoren gew\u00e4hlt. Sie senken die Erfolgschance \u2013 mehr Invention-Versuche und Datacores, also weniger Gewinn als bei \u201emeister Gewinn\u201c; das Ergebnisfenster zeigt, wie viel. Deine Charaktere, Mengen, Strukturen und Fracht werden nicht angefasst.",
        "Most profit with the fewest T2 jobs":
            "Meister Gewinn mit den wenigsten T2-Jobs",
        "Decryptors: fewest T2 copies \u2013 most runs per T2 copy where that saves a job (lower success chance, more invention attempts)":
            "Decryptoren: wenigste T2-Kopien \u2013 meiste Runs je T2-Kopie, wo das einen Job spart (kleinere Erfolgschance, mehr Invention-Versuche)",
        "Invention jobs: spread over your science slots":
            "Invention-Jobs: auf deine Science-Slots verteilt",
        "Now: profit {p} \u00b7 margin {m} % \u00b7 build time {z}":
            "Jetzt: Gewinn {p} \u00b7 Marge {m} % \u00b7 Bauzeit {z}",
        "stock {pct} %":
            "Bestand {pct} %",
        "Stock of the whole doctrine: its weakest ship decides - a doctrine with one ship missing cannot be flown.":
            "Bestand der ganzen Doctrine: ihr schwächstes Schiff entscheidet - eine Doctrine, der ein Schiff fehlt, kann nicht geflogen werden.",
        "The percentage and the thin bar show how much of the target quantity of this item is buyable here.":
            "Prozentzahl und dünner Balken zeigen, wie viel von der Zielmenge dieses Items hier kaufbar ist.",
        "The same total time the Run planner shows - for the characters and slots ticked there. Change them in the Run planner and this card follows.":
            "Dieselbe Gesamtzeit wie im Run planner - für die dort angehakten Charaktere und Slots. Ändere sie im Run planner, und diese Karte folgt.",
        "Includes {w} waiting for copying + invention.":
            "Enthält {w} Warten auf Copying + Invention.",
        "Margin {v} %":
            "Marge {v} %",
        "Profit divided by all costs of the plan (build, own trips, extra cost) - the same margin as in the build plan window.":
            "Gewinn geteilt durch alle Kosten des Plans (Bau, eigene Fahrten, Extrakosten) - dieselbe Marge wie im Bauplan-Fenster.",
        "Build time {z}":
            "Bauzeit {z}",
        "Total build time from the Run planner, as it stood when this plan was last saved.":
            "Gesamte Bauzeit aus dem Run planner, Stand beim letzten Speichern dieses Plans.",
        "Not stored yet – open the plan and save it once.":
            "Noch nicht gespeichert – Plan öffnen und einmal speichern.",
        "Build in parallel":
            "Gleichzeitig bauen",
        "Extra T1 copies for building: on ({n} item(s))":
            "Zusatzkopien (T1) für den Bau: an ({n} Item(s))",
        "Extra T1 copies for building: off (would not shorten the plan)":
            "Zusatzkopien (T1) für den Bau: aus (würden den Plan nicht verkürzen)",
        "Extra T1 copies for building":
            "Zusatzkopien (T1) für den Bau",
        "Makes extra copies of the T1 blueprint, so the T1 hull is built on several slots at once. Only when it shortens the plan.":
            "Macht Zusatzkopien der T1-Blaupause, damit die T1-Hülle auf mehreren Slots gleichzeitig gebaut wird. Nur wenn der Plan dadurch kürzer wird.",
        "No extra copies: they would not shorten this plan.":
            "Keine Zusatzkopien: sie würden diesen Plan nicht verkürzen.",
        "{n} item(s) get extra copies \u2013 plan {vor} \u2192 {nach}. See \u201eCopying\u201c in the Run planner.":
            "{n} Item(s) bekommen Zusatzkopien \u2013 Plan {vor} \u2192 {nach}. Siehe \u201eCopying\u201c im Run planner.",
        "extra copies for building":
            "Zusatzkopien für den Bau",
        "Extra copies so that the T1 item is built on several slots at once. Start this copy job AFTER the copies for the invention. The original builds one share itself.":
            "Zusatzkopien, damit das T1-Item auf mehreren Slots gleichzeitig gebaut wird. Diesen Kopierjob NACH den Kopien für die Invention starten. Das Original baut einen Teil selbst.",
        "Job slots: manufacturing":
            "Job-Slots: Fertigung",
        "Job slots: science":
            "Job-Slots: Science",
        "Job slots: reactions":
            "Job-Slots: Reaktionen",
        "Merge build plans":
            "Baupläne verschmelzen",
        "Merges several build plans into ONE multi build plan with one shopping list and one Run planner. \u201eUnmerge\u201c on the merged plan brings the old plans back.":
            "Verschmilzt mehrere Baupläne zu EINEM Multi-Bauplan mit einer Einkaufsliste und einem Run planner. \u201eUnmerge\u201c am verschmolzenen Plan holt die alten Pläne zurück.",
        "Merged: {names}":
            "Verschmolzen: {names}",
        "Unmerge build plan?":
            "Verschmelzung auflösen?",
        "Bring back the {n} original build plans exactly as they were and delete the merged plan \u201e{name}\u201c? Its ticks and job progress are lost.":
            "Die {n} ursprünglichen Baupläne genau so zurückholen, wie sie waren, und den verschmolzenen Plan \u201e{name}\u201c löschen? Seine Haken und sein Job-Fortschritt gehen verloren.",
        "{n} build plans are back as they were.":
            "{n} Baupläne sind wieder da, wie sie waren.",
        "You need at least two open build plans to merge (found: {n}).":
            "Zum Verschmelzen braucht es mindestens zwei offene Baupläne (gefunden: {n}).",
        "The ticked plans become ONE multi build plan; the old plans leave the list. Frozen plans stay frozen: purchase, runs, ticks and jobs are taken over, only the Run planner spreads the runs anew. Plans that are all not frozen yet are calculated anew as one plan. Frozen and not frozen cannot be mixed. \u201eUnmerge\u201c brings the old plans back exactly as they were.":
            "Die angehakten Pläne werden EIN Multi-Bauplan; die alten Pläne verschwinden aus der Liste. Eingefrorene Pläne bleiben eingefroren: Einkauf, Runs, Haken und Jobs werden übernommen, nur der Run planner verteilt die Runs neu. Sind alle noch nicht eingefroren, werden sie als ein Plan neu gerechnet. Eingefroren und nicht eingefroren lässt sich nicht mischen. \u201eUnmerge\u201c holt die alten Pläne genau so zurück, wie sie waren.",
        "Frozen and not frozen build plans cannot be merged together.\n\nNot frozen: {names}\n\nFreeze them first (after buying the materials) \u2013 or merge only plans that are all not frozen yet.":
            "Eingefrorene und nicht eingefrorene Baupläne lassen sich nicht zusammen verschmelzen.\n\nNicht eingefroren: {names}\n\nFriere sie zuerst ein (nach dem Einkauf) \u2013 oder verschmilz nur Pläne, die alle noch nicht eingefroren sind.",
        "(automatic)":
            "(automatisch)",
        "Name:":
            "Name:",
        "Merge":
            "Verschmelzen",
        "{n} build plans merged into one. \u201eUnmerge\u201c on its card brings them back.":
            "{n} Baupläne zu einem verschmolzen. \u201eUnmerge\u201c auf seiner Karte holt sie zurück.",
        "Unmerge":
            "Unmerge",
        "Brings back the {n} build plans this plan was merged from, exactly as they were, and deletes the merged plan.":
            "Holt die {n} Baupläne zurück, aus denen dieser Plan verschmolzen wurde - genau wie sie waren - und löscht den verschmolzenen Plan.",
        "It is a merged plan: the {n} original build plans stored in it are deleted too. Use \u201eUnmerge\u201c first to keep them.":
            "Das ist ein verschmolzener Plan: die {n} darin gespeicherten ursprünglichen Baupläne werden mitgelöscht. Zuerst \u201eUnmerge\u201c drücken, um sie zu behalten.",
        "Close the open build plan first – its character roles would otherwise be overwritten.":
            "Schließe zuerst den offenen Bauplan – seine Charakter-Rollen würden sonst überschrieben.",
        "<b>What this does:</b> MoMa takes several of your frozen build plans together and works out one split of your characters, slots and blueprints for all of them – so that you can build several plans at the same time with your characters, and they take about equally long.<br><br><b>After „Distribute“ nothing shifts any more:</b> each plan keeps its characters, roles and blueprints, its run planner stays as it is. A role given to one plan (e.g. „Build“ of a character) is greyed out in every other plan. Plans already running keep what they have; a plan you add later gets what is still free.":
            '<b>Was das macht:</b> MoMa nimmt mehrere deiner eingefrorenen Baupläne zusammen und rechnet EINE Aufteilung deiner Charaktere, Slots und Blaupausen für alle aus – so kannst du mit deinen Charakteren mehrere Baupläne gleichzeitig bauen, und sie brauchen etwa gleich lange.<br><br><b>Nach „Verteilen“ verschiebt sich nichts mehr:</b> jeder Plan behält seine Charaktere, Rollen und Blaupausen, sein Run planner bleibt, wie er ist. Eine Rolle, die ein Plan bekommen hat (z. B. „Build“ eines Charakters), ist in jedem anderen Plan ausgegraut. Schon laufende Pläne behalten, was sie haben; ein später dazugenommener Plan bekommt, was noch frei ist.',
        "Open this plan and save it once – then MoMa knows its jobs.":
            "Diesen Plan einmal öffnen und speichern – dann kennt MoMa seine Jobs.",
        "open and save once":
            "einmal öffnen und speichern",
        "Distribute":
            "Verteilen",
        "Tick two or more build plans.":
            "Hake mindestens zwei Baupläne an.",
        "Calculating …":
            "Rechne …",
        "<b>{name}</b>: no character left for one of its stages – tick fewer plans.":
            "<b>{name}</b>: für eine seiner Stufen ist kein Charakter mehr übrig – weniger Pläne anhaken.",
        "<b>{name}</b>: {z} in parallel (alone {a}) · {b} build / {r} reaction character(s)":
            "<b>{name}</b>: {z} gleichzeitig (allein {a}) · {b} Bau- / {r} Reaktions-Charakter(e)",
        "Too few blueprints to give every plan one: {liste} – these jobs have to take turns in the game.":
            "Zu wenige Blaupausen, um jedem Plan eine zu geben: {liste} – diese Jobs müssen sich im Spiel abwechseln.",
        "Times are the build stages only, without waiting for copying + invention.":
            "Die Zeiten sind nur die Baustufen, ohne Warten auf Copying + Invention.",
        "Build stages {z} (parallel)":
            "Baustufen {z} (gleichzeitig)",
        "Build time {z} (parallel)":
            "Bauzeit {z} (gleichzeitig)",
        "Untick all":
            "Alle abwählen",
        "These plans are already distributed. Distribute them again from scratch – with the characters ticked now? Runs already delivered or running stay as they are.":
            "Diese Pläne sind schon verteilt. Neu verteilen – mit den jetzt angehakten Charakteren? Schon gelieferte oder laufende Runs bleiben, wie sie sind.",
        "Right-click: use only this character.":
            "Rechtsklick: nur diesen Charakter verwenden.",
        "Loading your blueprints from ESI …":
            "Lade deine Blaupausen aus ESI …",
        "Distributing characters and blueprints …":
            "Verteile Charaktere und Blaupausen …",
        "Refreshing the plan list …":
            "Aktualisiere die Planliste …",
        "Dissolving …":
            "Löse auf …",
        "Opening …":
            "Öffne …",
        "<b>Characters to use:</b> untick what a character must not do for these plans – e.g. a trading character that is not at your build structures.":
            "<b>Charaktere:</b> nimm den Haken weg, wo ein Charakter für diese Pläne nichts tun soll – z. B. ein Handels-Charakter, der nicht an deinen Baustrukturen ist.",
        "{n} elsewhere":
            "{n} woanders",
        "not at a linked build structure – yours, but it only counts once it lies (or runs in a job) there":
            "nicht an einer verknüpften Baustruktur – gehört dir, zählt aber erst, wenn sie dort liegt (oder dort in einem Job läuft)",
        "PARALLEL BUILD PLANS":
            "GLEICHZEITIGE BAUPLÄNE",
        "{n} plans":
            "{n} Pläne",
        "all finished after {z}":
            "alle fertig nach {z}",
        "profit together {p}":
            "Gewinn zusammen {p}",
        "margin {m} %":
            "Marge {m} %",
        "+ {w} waiting for copying + invention":
            "+ {w} Warten auf Kopieren + Invention",
        "{name}: shared by {plans}":
            "{name}: geteilt von {plans}",
        "Open and save every plan once – then copying + invention are included.":
            "Öffne und speichere jeden Plan einmal – dann zählen Kopieren + Invention mit.",
        "Calculated with the runs still open in each plan (as of the last time its Run planner was open).":
            "Gerechnet mit den noch offenen Runs jedes Plans (Stand: als sein Run planner zuletzt offen war).",
        "Blueprints: ESI did not answer completely – calculated with the blueprints known at the last save.":
            "Blaupausen: ESI hat nicht vollständig geantwortet – gerechnet mit den Blaupausen vom letzten Speichern.",
        "Blueprints loaded fresh from ESI.":
            "Blaupausen frisch aus ESI geladen.",
        "Redistribute the rest":
            "Rest neu verteilen",
        "For plans already being built in parallel: what is delivered, ticked or running in the game stays as it is – only the runs not started yet are spread over all characters again. Each plan knows its open runs from the last time its Run planner was open.":
            "Für Pläne, die schon gleichzeitig gebaut werden: was geliefert, abgehakt oder im Spiel am Laufen ist, bleibt wie es ist – nur die noch nicht gestarteten Runs werden neu auf alle Charaktere verteilt. Jeder Plan kennt seine offenen Runs von dem Moment, als sein Run planner zuletzt offen war.",
        "Used by build plan „{name}“ (Build in parallel).":
            "Belegt von Bauplan „{name}“ (Gleichzeitig bauen).",
        "Freeze this plan first (\u201eFreeze plan \u2013 then buy\u201c).":
            'Friere diesen Plan zuerst ein („Plan einfrieren – dann kaufen“).',
        "not frozen yet":
            "noch nicht eingefroren",
        "All plans finished after <b>{z}</b>":
            "Alle Pläne fertig nach <b>{z}</b>",
        "profit together <b style='color:{f}'>{p}</b>":
            "Gewinn zusammen <b style='color:{f}'>{p}</b>",
        "margin <b style='color:{f}'>{m} %</b>":
            "Marge <b style='color:{f}'>{m} %</b>",
        "{n} plan(s) have no profit estimate yet – they are missing in the profit and margin.":
            "{n} Plan/Pläne haben noch keine Gewinnschätzung – sie fehlen in Gewinn und Marge.",
        "Dissolve parallel build":
            "Gleichzeitiges Bauen auflösen",
        "Ends building in parallel: no role and no blueprint is reserved any more, every plan calculates on its own again. You are asked whether the material reservation of these plans should be released as well.":
            "Beendet das gleichzeitige Bauen: keine Rolle und keine Blaupause ist mehr reserviert, jeder Plan rechnet wieder für sich. Du wirst gefragt, ob auch die Material-Reservierung dieser Pläne freigegeben werden soll.",
        "{n} of these plans hold a material reservation. Release it as well? Then other plans may use that material again.":
            "{n} dieser Pläne halten eine Material-Reservierung. Auch sie freigeben? Dann dürfen andere Pläne dieses Material wieder benutzen.",
        "Dissolved – no role and no blueprint is reserved any more.":
            "Aufgelöst – keine Rolle und keine Blaupause ist mehr reserviert.",
        "Material reservation of {n} plan(s) released.":
            "Material-Reservierung von {n} Plan/Plänen freigegeben.",
        "Saved into this build plan.":
            "In diesem Bauplan gespeichert.",
        "Not touched: characters and their ticks, quantities, structures, freight.":
            "Nicht angefasst: Charaktere und ihre Haken, Mengen, Strukturen, Fracht.",
        "Auto-Decryptor \u2026": "Auto-Decryptor \u2026",
        "Pick a goal \u2013 the decryptor of every blueprint in this tab is set at once and the invention jobs are distributed. Cards with \u201eOwn T2 BPC\u201c are left out.":
            "W\u00e4hle ein Ziel \u2013 der Decryptor jeder Blaupause in diesem Reiter wird auf einmal gesetzt und die Invention-Jobs werden verteilt. Karten mit \u201eEigene T2-BPC\u201c bleiben aussen vor.",
        "Skill": "Skill",
        "Show my skills": "Meine Skills zeigen",
        "My skills": "Meine Skills",
        "Opens a table with the manufacturing, reaction, science, invention and reprocessing skills of all your characters \u2013 coloured green / yellow / red. Uses the skills last loaded with \u201eLoad skills\u201c.":
            "\u00d6ffnet eine Tabelle mit den Bau-, Reaktions-, Science-, Invention- und Reprocessing-Skills all deiner Charaktere \u2013 gr\u00fcn / gelb / rot gef\u00e4rbt. Nutzt die zuletzt mit \u201eSkills laden\u201c geholten Skills.",
        "Skill levels as last loaded with \u201eLoad skills\u201c. Green = 4\u20135, yellow = 2\u20133, red = 0\u20131. \u201e\u2013\u201c = no skills loaded for this character.":
            "Skill-Stufen, wie zuletzt mit \u201eSkills laden\u201c geholt. Gr\u00fcn = 4\u20135, Gelb = 2\u20133, Rot = 0\u20131. \u201e\u2013\u201c = f\u00fcr diesen Charakter sind keine Skills geladen.",
        "Average of all skills below": "Durchschnitt aller Skills darunter",
        "Invention: encryption": "Invention: Encryption",
        "Invention: datacore skills": "Invention: Datacore-Skills",
        "Auto-distribute invention jobs": "Auto-Verteilen: Invention-Jobs",
        "Sets the slider \u201eInvention jobs at once\u201c of every blueprint: the science slots of your characters are shared out, the longest invention gets the most parallel jobs, so everything is done as early as possible. Only characters with the Inv tick in the Run planner count \u2013 tick Inv and Copy there first. Changes no quantities and no costs.":
            "Stellt den Regler \u201eInvention-Jobs gleichzeitig\u201c jeder Blaupause: die Science-Slots deiner Charaktere werden aufgeteilt, die l\u00e4ngste Invention bekommt die meisten Jobs gleichzeitig, damit alles so fr\u00fch wie m\u00f6glich fertig ist. Es z\u00e4hlen nur Charaktere mit Inv-Haken im Runplaner \u2013 setze dort zuerst Inv und Copy. \u00c4ndert keine Mengen und keine Kosten.",
        "{j} invention job(s) spread over {s} science slots of {c} character(s). Only characters with the Inv tick in the Run planner count \u2013 have you ticked Inv and Copy for all of them there?":
            "{j} Invention-Job(s) auf {s} Science-Slots von {c} Charakter(en) verteilt. Es z\u00e4hlen nur Charaktere mit Inv-Haken im Runplaner \u2013 hast du dort f\u00fcr alle Inv und Copy angehakt?",
        "The sliders show {r}: a blueprint copy holds only a limited number of runs in EVE, so some blueprints need more copies and run more jobs at once.":
            "Die Regler zeigen {r}: eine Blaupausen-Kopie tr\u00e4gt in EVE nur eine begrenzte Zahl Runs, deshalb brauchen manche Blaupausen mehr Kopien und fahren mehr Jobs gleichzeitig.",
        "{x} character(s) with the Inv tick lack the skills for these blueprints \u2013 their slots do not count here.":
            "{x} Charakter(e) mit Inv-Haken haben die Skills f\u00fcr diese Blaupausen nicht \u2013 ihre Slots z\u00e4hlen hier nicht mit.",
        "No character has the Inv tick in the Run planner \u2013 spread over the {s} free science slots from the field above. Tick Inv and Copy for your characters in the Run planner, then press again.":
            "Kein Charakter hat den Inv-Haken im Runplaner \u2013 verteilt auf die {s} freien Science-Slots aus dem Feld oben. Setze im Runplaner Inv und Copy f\u00fcr deine Charaktere und dr\u00fccke dann nochmal.",
        "Suggestions for this plan": "Vorschl\u00e4ge f\u00fcr diesen Plan",
        "Shared": "Gemeinsam",
        "Shared ISK": "Gemeinsam ISK",
        "Part of this item made from components and reactions your plan builds itself (at its production depth) \u2013 the more is shared, the smaller the material list stays. Shared ISK = that value per unit; the list is sorted by it.":
            "Anteil dieses Items aus Komponenten und Reaktionen, die dein Plan selbst baut (bei seiner Production depth) \u2013 je mehr gemeinsam ist, desto kleiner bleibt die Materialliste. Gemeinsam ISK = dieser Wert je St\u00fcck; danach ist die Liste sortiert.",
        "Load your blueprints in \u201eMy Blueprints\u201c first \u2013 the suggestions "
        "come from their profit calculation.":
            "Lade zuerst deine Blaupausen in \u201eMy Blueprints\u201c \u2013 die "
            "Vorschl\u00e4ge kommen aus deren Gewinnrechnung.",
        "No end product of your blueprints fits: same tech level ({tech}), "
        "profitable and a margin of at least {m} %.":
            "Kein Endprodukt deiner Blaupausen passt: gleiche Tech-Stufe ({tech}), "
            "lohnend und eine Marge von mindestens {m} %.",
        "{n} end products from your blueprints, tech level {tech}, margin at least "
        "{m} % (this plan) \u2013 so the bundle margin cannot drop. Right-click adds "
        "them to this plan.":
            "{n} Endprodukte aus deinen Blaupausen, Tech-Stufe {tech}, Marge mindestens "
            "{m} % (dieser Plan) \u2013 so kann die B\u00fcndel-Marge nicht sinken. "
            "Rechtsklick f\u00fcgt sie diesem Plan hinzu.",
        "Add to this build plan ({n})": "Zu diesem Bauplan hinzuf\u00fcgen ({n})",
        "Delete build plan?": "Bauplan l\u00f6schen?",
        "Are you sure you want to delete the build plan \u201e{name}\u201c?":
            "Bist du sicher, dass du den Bauplan \u201e{name}\u201c l\u00f6schen willst?",
        "IMPORTANT: freeze the plan, then buy right away \u2013 the material prices of this moment are saved as your cost.":
            "WICHTIG: Friere den Plan ein und kaufe dann gleich \u2013 die Materialpreise dieses Moments werden als dein Einkaufspreis gespeichert.",
        "Saves today's material prices as your purchase cost \u2013 buy right after freezing.":
            "Speichert die heutigen Materialpreise als deinen Einkaufspreis \u2013 kaufe direkt nach dem Einfrieren.",
        "\u2212 Freight service": "\u2212 Frachtdienst",
        "of which freight service": "davon Frachtdienst",
        "Includes freight of {isk}: units sold somewhere else than where they "
        "were bought or built, m\u00b3 \u00d7 your current rate ({satz} ISK/m\u00b3).":
            "Enth\u00e4lt Fracht von {isk}: Stück, die woanders verkauft als "
            "gekauft oder gebaut wurden, m\u00b3 \u00d7 dein aktueller Satz ({satz} ISK/m\u00b3).",
        "Build time {tot} \u2013 the stages run one after another, the longest is highlighted.":
            "Bauzeit {tot} \u2013 die Stufen laufen nacheinander, die l\u00e4ngste ist hervorgehoben.",
        "{runs} runs, {d}":
            "{runs} Runs, {d}",
        "You have":
            "Du hast",
        "Saves":
            "Spart",
        "How many more of this blueprint or formula to buy.":
            "Wie viele du von dieser Blaupause oder Formel dazukaufen solltest.",
        "If you buy the whole list: without this kind the plan would "
        "take this much longer. The kinds work together, so this column "
        "does not add up to the total below.":
            "Wenn du die ganze Liste kaufst: ohne diese Sorte w\u00fcrde der Plan "
            "so viel l\u00e4nger dauern. Die Sorten wirken zusammen, deshalb "
            "ergibt diese Spalte nicht die Summe darunter.",
        "Blueprints worth buying: calculating \u2026":
            "Lohnende Blaupausen: wird gerechnet \u2026",
        "Blueprints worth buying: calculating \u2026 (step {i})":
            "Lohnende Blaupausen: wird gerechnet \u2026 (Schritt {i})",
        "Blueprints worth buying: could not be calculated (see fehler.log).":
            "Lohnende Blaupausen: konnte nicht gerechnet werden (siehe fehler.log).",
        "Blueprints worth buying \u2013 to get close to the "
        "shortest build time your job slots allow:":
            "Lohnende Blaupausen \u2013 um nah an die k\u00fcrzeste Bauzeit zu "
            "kommen, die deine Job-Slots erlauben:",
        "Buy all {n} listed ({k} blueprints/formulas): build time "
        "{neu} instead of {alt} \u2013 saves {d}.":
            "Kaufst du alle {n} gelisteten ({k} Blaupausen/Formeln): Bauzeit "
            "{neu} statt {alt} \u2013 spart {d}.",
        "With unlimited blueprints: {tot} \u2013 then copying "
        "+ invention, as set now, are the limit.":
            "Mit unbegrenzt vielen Blaupausen: {tot} \u2013 dann begrenzen "
            "Copying + Invention, wie jetzt eingestellt.",
        "With unlimited blueprints: {tot} \u2013 the rest is "
        "limited by job slots.":
            "Mit unbegrenzt vielen Blaupausen: {tot} \u2013 den Rest begrenzen "
            "die Job-Slots.",
        "Blueprints worth buying: no single kind saves a noticeable "
        "amount of time (all of them together: {d}).":
            "Lohnende Blaupausen: keine einzelne Sorte spart sp\u00fcrbar Zeit "
            "(alle zusammen: {d}).",
        "Which end products need this?":
            "Welche Endprodukte brauchen das?",
        "This plan has only one end product.":
            "Dieser Plan hat nur ein Endprodukt.",
        "No end product of this plan needs {name}.":
            "Kein Endprodukt dieses Plans braucht {name}.",
        "Needed for":
            "Gebraucht f\u00fcr",
        "{name}: these end products need it. Swapping the biggest one "
        "out saves more than buying blueprints.":
            "{name}: Diese Endprodukte brauchen es. Das gr\u00f6\u00dfte "
            "auszutauschen spart mehr, als Blaupausen zu kaufen.",
        "In plan":
            "Im Plan",
        "Needs":
            "Braucht",
        "How many units of this item the end product needs in this "
        "plan, through all stages.":
            "Wie viele St\u00fcck dieses Items das Endprodukt in diesem Plan "
            "braucht, \u00fcber alle Stufen.",
        "{teile} kept for {plan}":
            "{teile} geh\u00f6ren zu {plan}",
        "{teile} (copies \u00d7 runs) are kept for {plan} \u2013 that plan "
        "stands higher in \u201eMy build plans\u201c.":
            "{teile} (Kopien \u00d7 Runs) sind f\u00fcr {plan} vorgesehen \u2013 "
            "dieser Plan steht in \u201eMeine Baupl\u00e4ne\u201c weiter oben.",
        "The attempts stay as planned until all invention jobs of this plan "
        "are delivered. If T2 blueprints are missing then, a new round is "
        "planned.":
            "Die Versuche bleiben wie geplant, bis alle Invention-Jobs dieses "
            "Plans abgeliefert sind. Fehlen dann T2-Blaupausen, wird eine neue "
            "Runde geplant.",
        "Unfortunately some inventions failed ({ok} of {n} succeeded). For "
        "the missing T2 blueprints, new copies and {k} new invention attempts "
        "are planned below: {liste}. The shopping list may have grown \u2013 "
        "check datacores and decryptors before you start.":
            "Leider sind einige Inventions fehlgeschlagen ({ok} von {n} "
            "gelungen). F\u00fcr die fehlenden T2-Blaupausen sind unten neue "
            "Kopien und {k} neue Invention-Versuche geplant: {liste}. Die "
            "Einkaufsliste wurde eventuell erg\u00e4nzt \u2013 pr\u00fcf "
            "Datacores und Decryptoren, bevor du startest.",
        "Enough inventions succeeded, but T2 blueprints are missing at your "
        "linked structures: {liste}. Maybe they lie elsewhere or have a lower "
        "ME/TE. No new attempts are planned.":
            "Es sind genug Inventions gelungen, aber T2-Blaupausen fehlen in "
            "deinen verkn\u00fcpften Strukturen: {liste}. Vielleicht liegen sie "
            "woanders oder haben eine niedrigere ME/TE. Neue Versuche sind "
            "nicht geplant.",
        "more attempts needed":
            "weitere Versuche n\u00f6tig",
        "no slot free":
            "kein Slot frei",
        "{o} run(s) of this line are still to start – "
        "click copies {r}.":
            "{o} Run(s) dieser Zeile sind noch zu starten – Klick "
            "kopiert {r}.",
        "{n} run(s) more than planned":
            "{n} Run(s) mehr als geplant",
        "EVE reports {n} run(s) more for this item "
        "than the plan needs (jobs started since the "
        "plan was frozen). If they used material of "
        "this plan, it is missing somewhere else "
        "\u2013 the Materials tab shows what to buy "
        "again.":
            "EVE meldet f\u00fcr dieses Item {n} Run(s) mehr, als der Plan "
            "braucht (Jobs seit dem Einfrieren des Plans). Haben sie Material "
            "dieses Plans verbraucht, fehlt es an anderer Stelle \u2013 der "
            "Materialien-Reiter zeigt, was nachzukaufen ist.",
        "You are working on this item: the numbers of "
        "this line stay as they were when you started. "
        "Once no new job has appeared for an hour, MoMa "
        "checks the line and shows what is still open.":
            "Du arbeitest an diesem Item: Die Zahlen dieser Zeile bleiben "
            "so, wie sie bei deinem Beginn standen. Sobald eine Stunde lang "
            "kein neuer Job dazugekommen ist, pr\u00fcft MoMa die Zeile und "
            "zeigt, was noch offen ist.",
        "This character has no free slot left for this line. "
        "{name} has {n} free \u2013 start the job "
        "there; MoMa counts it for this line no "
        "matter who runs it.":
            "Dieser Charakter hat f\u00fcr diese Zeile keinen Slot mehr frei. {name} hat {n} "
            "frei \u2013 starte den Job dort; MoMa z\u00e4hlt ihn f\u00fcr diese "
            "Zeile, egal wer ihn f\u00e4hrt.",
        "No ticked character has a free slot left "
        "for this line. The next one frees up at {name} in "
        "about {zeit} \u2013 start the job then.":
            "Kein angekreuzter Charakter hat f\u00fcr diese Zeile noch einen Slot frei. Der "
            "n\u00e4chste wird bei {name} in etwa {zeit} frei \u2013 starte den "
            "Job dann.",
        "Planned: {p} runs, all of them are done. Still to run: {n}.":
            "Geplant: {p} Runs, alle sind fertig. Noch zu fahren: {n}.",
        "{a}/{b} runs already started":
            "{a}/{b} Runs schon gestartet",
        "{a}/{b} runs \u00b7 {c} open":
            "{a}/{b} Runs \u00b7 {c} offen",
        "EVE reports jobs for {a} of the {b} runs of this "
        "row \u2013 {c} runs are still to start. Small jobs "
        "count too: the sum of the runs decides.":
            "EVE meldet Jobs f\u00fcr {a} der {b} Runs dieser Zeile \u2013 {c} "
            "Runs sind noch zu starten. Kleine Jobs z\u00e4hlen auch: Es "
            "entscheidet die Summe der Runs.",
        "shared with another plan":
            "mit anderem Plan geteilt",
        "Another build plan higher up in \u201eMy Buildplans"
        "\u201c invents the same blueprint and counts the "
        "invention jobs. This plan keeps its full need "
        "\u2013 no job is counted here.":
            "Ein Bauplan weiter oben in \u201eMy Buildplans\u201c erfindet "
            "dieselbe Blaupause und z\u00e4hlt die Invention-Jobs. Dieser Plan "
            "beh\u00e4lt seinen vollen Bedarf \u2013 hier z\u00e4hlt kein Job.",
        "{n} runs in own copies with lower ME or TE are "
        "not counted \u2013 the plan calculates with ME "
        "{me} % / TE {te} %":
            "{n} Runs in eigenen Kopien mit schlechterer ME oder TE z\u00e4hlen "
            "nicht \u2013 der Plan rechnet mit ME {me} % / TE {te} %",
        "{a} of the {b} runs of this row are covered: by "
        "T1 copies you own (or by attempts that are "
        "already started) and by running copy jobs. The "
        "rest is still to copy.":
            "{a} der {b} Runs dieser Zeile sind gedeckt: durch T1-Kopien, die "
            "du besitzt (oder durch schon gestartete Versuche), und durch "
            "laufende Kopierjobs. Der Rest ist noch zu kopieren.",
        "already in your hangar: {teile}":
            "schon in deinem Hangar: {teile}",
        "You own copies that fit the invention jobs of this "
        "plan (copies \u00d7 runs). Nothing to copy here.":
            "Du besitzt Kopien, die zu den Invention-Jobs dieses Plans "
            "passen (Kopien \u00d7 Runs). Hier ist nichts zu kopieren.",
        "You also own {teile} (copies \u00d7 runs). They are not "
        "counted: every invention job of this plan needs its own "
        "copy with at least {n} runs.":
            "Du besitzt au\u00dferdem {teile} (Kopien \u00d7 Runs). Sie z\u00e4hlen "
            "nicht: Jeder Invention-Job dieses Plans braucht seine eigene "
            "Kopie mit mindestens {n} Runs.",
        "{name}: you have {teile}, needed are copies with {n} runs":
            "{name}: du hast {teile}, gebraucht werden Kopien mit {n} Runs",
        "These copies do not fit the jobs of the Run planner and are not counted (copies \u00d7 runs): {liste}":
            "Diese Kopien passen nicht zu den Jobs im Run planner und z\u00e4hlen nicht (Kopien \u00d7 Runs): {liste}",
        "Covered: you own enough T1 copies for the "
        "attempts that are still to start, or these "
        "attempts are already running.":
            "Gedeckt: Du besitzt genug T1-Kopien f\u00fcr die Versuche, die noch "
            "zu starten sind, oder diese Versuche laufen schon.",
        "The attempts of the plan are used up, but T2 "
        "copies are still missing \u2013 usually because "
        "fewer inventions succeeded than planned. The "
        "datacores and decryptors for these attempts are "
        "on the Materials tab and the shopping list.":
            "Die Versuche des Plans sind aufgebraucht, es fehlen aber noch "
            "T2-Kopien \u2013 meist, weil weniger Erfindungen gelungen sind "
            "als geplant. Datacores und Decryptoren f\u00fcr diese Versuche "
            "stehen im Materialien-Reiter und auf der Einkaufsliste.",
        "Another character than planned runs it ({name}).":
            "Ein anderer Charakter als geplant f\u00e4hrt ihn ({name}).",
        "Build complete ships":
            "Ganze Schiffe bauen",
        "For finished ships, for example to sell them as contracts: "
        "choose the ships and open ONE build plan for them \u2013 each "
        "ship with its whole fit (hull, modules, ammunition, cargo) "
        "times the number of ships. Ticks and the market stock are "
        "ignored here. What is cheaper to buy, the build plan buys.":
            "F\u00fcr fertige Schiffe, zum Beispiel um sie als Contract zu "
            "verkaufen: w\u00e4hle die Schiffe und \u00f6ffne EINEN Bauplan "
            "daf\u00fcr \u2013 jedes Schiff mit seinem ganzen Fit (Rumpf, Module, "
            "Munition, Cargo) mal der Zahl der Schiffe. Haken und "
            "Marktbestand z\u00e4hlen hier nicht. Was g\u00fcnstiger zu kaufen "
            "ist, kauft der Bauplan.",
        "{name}: which ships do you want in the build plan?":
            "{name}: Welche Schiffe sollen in den Bauplan?",
        "Each ship comes with its whole fit \u2013 hull, modules, "
        "ammunition and cargo, times the number of ships. What is "
        "cheaper to buy, the build plan buys.":
            "Jedes Schiff kommt mit seinem ganzen Fit \u2013 Rumpf, Module, "
            "Munition und Cargo, mal der Zahl der Schiffe. Was g\u00fcnstiger "
            "zu kaufen ist, kauft der Bauplan.",
        "This doctrine has no ships with a fit yet.":
            "Diese Doctrine hat noch keine Schiffe mit einem Fit.",
        "Tick at least one ship.":
            "Hake mindestens ein Schiff an.",
        "Expected profit: at least {x}":
            "Erwarteter Gewinn: mindestens {x}",
        "Cost of your trading items \u00d7 your target margin of {pct} % (Settings). The real sale price is only known on the day you sell. Build plan material is not counted.":
            "Kosten deiner Handelsware \u00d7 deine Ziel-Marge von {pct} % (Einstellungen). Den echten Verkaufspreis kennt erst der Verkaufstag. Bauplan-Material z\u00e4hlt nicht mit.",
        "Counted at the recommended price of {p}: the market pays less than your target margin of {pct} % right now.":
            "Gerechnet zum empfohlenen Preis von {p}: der Markt gibt gerade weniger her als deine Ziel-Marge von {pct} %.",
        "Expected profit: unknown \u2013 cost or sale price missing":
            "Erwarteter Gewinn: unbekannt \u2013 Kosten oder Verkaufspreis "
            "fehlen",
        "Build plans: freight already in the build cost":
            "Baupl\u00e4ne: Fracht schon in den Baukosten",
        "The build plan already contains the trip to the sell hub. Nothing is added on top.":
            "Der Bauplan enth\u00e4lt die Fahrt zum Verkaufs-Hub schon. Es "
            "kommt nichts obendrauf.",
        "{n} of the {m} planned units are built and lie at the hub chosen at the top. Profit counts only these.":
            "{n} der {m} geplanten St\u00fcck sind gebaut und liegen am oben "
            "gew\u00e4hlten Hub. Der Gewinn z\u00e4hlt nur diese.",
        "{k} of {n} rows counted, {u} without cost or sale price":
            "{k} von {n} Zeilen gerechnet, {u} ohne Kosten oder Verkaufspreis",
        "Profit after sales tax and broker fee if every row of this "
        "list sells at the price shown here \u2013 in both modes. Build "
        "plan rows count at least your target margin. Costs "
        "are your average purchase price (with the broker fee of your "
        "own buy orders) or build cost plus freight. Only units that "
        "lie at the hub count. Rows without a "
        "known cost or sale price are not counted.":
            "Gewinn nach Sales Tax und Broker Fee, wenn jede Zeile dieser "
            "Liste zum hier gezeigten Preis verkauft wird \u2013 in beiden "
            "Modi. Bauplan-Zeilen z\u00e4hlen mindestens mit deiner "
            "Ziel-Marge. Kosten sind dein Durchschnitts-Einkaufspreis (samt der "
            "Broker Fee deiner eigenen Kauf-Orders) oder die Baukosten plus "
            "Fracht. Es z\u00e4hlen nur St\u00fcck, die am Hub "
            "liegen. Zeilen ohne bekannte Kosten oder "
            "Verkaufspreis z\u00e4hlen nicht mit.",
        "Margin after freight of {isk} per unit (units bought or built away from the hub). "
        "Without freight: {ohne}.":
            "Marge nach Fracht von {isk} je St\u00fcck (St\u00fcck, die nicht am Hub "
            "gekauft oder gebaut wurden). Ohne Fracht: {ohne}.",
        "Only blueprints whose product belongs to this faction. Ships of one "
        "faction often share components and materials \u2013 good for a multi "
        "build plan. Most modules and rigs have no faction.":
            "Nur Blaupausen, deren Produkt zu dieser Fraktion geh\u00f6rt. Schiffe "
            "einer Fraktion teilen oft Komponenten und Materialien \u2013 gut "
            "f\u00fcr einen Multiplan. Die meisten Module und Rigs haben keine "
            "Fraktion.",
        "Already included in the build cost above (\u201eFreight in decision\u201c "
        "is on) \u2013 not deducted a second time.":
            "Steckt schon in den Baukosten dar\u00fcber (\u201eFracht "
            "mitentscheiden\u201c ist an) \u2013 wird nicht ein zweites Mal "
            "abgezogen.",
        "ISK/m\u00b3 \u00d7 volume of the shopping list, deducted from the profit.":
            "ISK/m\u00b3 \u00d7 Volumen der Einkaufsliste, wird vom Gewinn abgezogen.",
        "Freeze \u201e{name}\u201c now?\n\nFreezing fixes quantities, prices and the "
        "run planner split, and from then on your ESI jobs count as progress. "
        "The shopping list only lists frozen plans \u2013 you can also freeze "
        "later with \u201eFreeze plan \u2013 then buy\u201c in the plan.":
            "\u201e{name}\u201c jetzt einfrieren?\n\nEinfrieren h\u00e4lt Mengen, "
            "Preise und die Aufteilung im Runplaner fest, und ab dann z\u00e4hlen "
            "deine ESI-Jobs als Fortschritt. Die Einkaufsliste f\u00fchrt nur "
            "eingefrorene Pl\u00e4ne \u2013 einfrieren kannst du auch sp\u00e4ter "
            "\u00fcber \u201ePlan einfrieren \u2013 dann kaufen\u201c im Plan.",
        "Net profit per unit divided by this product's cost per unit (incl. "
        "its share of freight and extra costs) \u2013 the same formula as the "
        "margin above.":
            "Nettogewinn je St\u00fcck geteilt durch die Kosten je St\u00fcck "
            "dieses Produkts (inkl. Anteil an Fracht und Extrakosten) \u2013 "
            "dieselbe Formel wie die Marge oben.",
        "Sale price minus sales tax and broker fee ({pct} %), minus this "
        "product's share of the build cost and of freight and extra costs. "
        "Quantity \u00d7 this column, summed over all end products, is the total "
        "profit above.":
            "Verkaufspreis abz\u00fcglich Verkaufssteuer und Broker-Geb\u00fchr "
            "({pct} %), abz\u00fcglich des Anteils dieses Produkts an den "
            "Baukosten und an Fracht und Extrakosten. Menge \u00d7 diese Spalte, "
            "\u00fcber alle Endprodukte summiert, ergibt den Gesamtgewinn oben.",
        "Sum over all end products: {v} ISK \u2013 this is the total profit "
        "above.":
            "Summe \u00fcber alle Endprodukte: {v} ISK \u2013 das ist der "
            "Gesamtgewinn oben.",
        "{n} end product(s) have no sale price \u2013 the sum is therefore "
        "incomplete.":
            "{n} Endprodukte haben keinen Verkaufspreis \u2013 die Summe ist "
            "deshalb unvollst\u00e4ndig.",
        # Rueckfrage VOR dem Bearbeiten eines eingefrorenen/reservierenden
        # Buendels (Nutzer-Entscheid 21.09.2026).
        "This multi build plan has no end products.":
            "Dieser Multi-Bauplan hat keine Endprodukte.",
        "These build plans were changed since this multi build plan was "
        "saved:\n\u2022 {names}\n\nTake over their current quantity, ME and TE? "
        "(No = keep the multi build plan as it is.)":
            "Diese Baupl\u00e4ne wurden seit dem Speichern dieses Multi-Bauplans "
            "ge\u00e4ndert:\n\u2022 {names}\n\nIhre aktuelle Menge, ME und TE "
            "\u00fcbernehmen? (Nein = Multi-Bauplan bleibt, wie er ist.)",
        "A multi build plan is always ONE bundle. Change the quantity per end "
        "product in the multi build plan.":
            "Ein Multi-Bauplan ist immer EIN B\u00fcndel. Die St\u00fcckzahl je "
            "Endprodukt \u00e4nderst du im Multi-Bauplan.",
        "END PRODUCT OF THIS PLAN":
            "ENDPRODUKT DIESES PLANS",
        "END PRODUCTS OF THIS BUNDLE": "ENDPRODUKTE DIESES B\u00dcNDELS",
        "Cost per unit = this product's share of the bundle: shared "
        "intermediates (and their surplus) are split by demand, its own job "
        "and invention costs are its own. The sum over all end products is "
        "exactly the bundle's total cost.":
            "Kosten je St\u00fcck = der Anteil dieses Produkts am B\u00fcndel: geteilte "
            "Zwischenprodukte (samt \u00dcberschuss) werden nach Bedarf aufgeteilt, "
            "eigene Job- und Invention-Kosten geh\u00f6ren ihm allein. Die Summe "
            "\u00fcber alle Endprodukte ist genau die Gesamtsumme des B\u00fcndels.",
        # Multi-Bauplan, Schritt 4: je Endprodukt (mw_multi_bauplan.py).
        "Own BPC": "Eigene BPC",
        "Runs/BPC": "Runs/BPC",
        "Quantity, ME/TE and \u201eOwn T2 BPC\u201c belong to EACH end product here. "
        "T2 ends take ME/TE from their decryptor (Invention tab); tick "
        "\u201eOwn T2 BPC\u201c to build from your own copy with its own values.":
            "Menge, ME/TE und \u201eEigene T2-BPC\u201c geh\u00f6ren hier zu JEDEM Endprodukt "
            "einzeln. T2-Enden nehmen ME/TE aus ihrem Decryptor "
            "(Invention-Reiter); \u201eEigene T2-BPC\u201c anhaken, um stattdessen aus "
            "der eigenen Kopie mit deren Werten zu bauen.",
        "\u26a0 Unclear whether you invent or build from your own copies: "
        "{items}. The plan INVENTS these (datacores, attempts) \u2013 tick "
        "\u201eOwn T2 BPC\u201c if you build from the copies in your hangar.":
            "\u26a0 Unklar, ob du erfindest oder aus eigenen Kopien baust: "
            "{items}. Der Plan ERFINDET diese (Datacores, Versuche) \u2013 "
            "\u201eEigene T2-BPC\u201c anhaken, wenn du aus den Kopien im Hangar baust.",
        "{name} ({n} own copies)": "{name} ({n} eigene Kopien)",
        "How many of THIS end product the bundle builds.":
            "Wie viele St\u00fcck von DIESEM Endprodukt das B\u00fcndel baut.",
        "Material efficiency of YOUR blueprint copy of this end product "
        "(0\u201310 %).":
            "Materialeffizienz DEINER Blaupausen-Kopie dieses Endprodukts "
            "(0\u201310 %).",
        "Time efficiency of YOUR blueprint copy of this end product "
        "(0\u201320 %).":
            "Zeiteffizienz DEINER Blaupausen-Kopie dieses Endprodukts "
            "(0\u201320 %).",
        "Comes from the invention (2 % base plus decryptor) \u2013 an invented "
        "copy has no researched ME. Tick \u201eOwn T2 BPC\u201c to enter your own "
        "copy's value.":
            "Kommt aus der Invention (2 % Basis plus Decryptor) \u2013 eine "
            "erfundene Kopie hat keine erforschte ME. Hak \u201eEigene T2-BPC\u201c an, "
            "um den Wert deiner eigenen Kopie einzutragen.",
        "On: you already own a blueprint copy of this end product \u2013 its "
        "ME/TE below are yours to set, and invention is left out of the "
        "calculation for THIS product (no invention cost). Off: the ME "
        "comes from the invention (2 % base plus decryptor) and cannot "
        "be edited. A T1 copy for the invention does NOT belong here "
        "\u2013 the plan finds it by itself.":
            "An: du hast schon eine Blaupausen-Kopie dieses Endprodukts \u2013 "
            "ME/TE daneben geh\u00f6ren dir, und die Invention f\u00e4llt f\u00fcr DIESES "
            "Produkt aus der Rechnung (keine Invention-Kosten). Aus: die ME "
            "kommt aus der Invention (2 % Basis plus Decryptor) und ist "
            "nicht \u00e4nderbar. Eine T1-Kopie f\u00fcr die Invention geh\u00f6rt "
            "NICHT hierher \u2013 die findet der Plan selbst.",
        "running since {t}": "l\u00e4uft seit {t}",
        "{name}  ({n} jobs)": "{name}  ({n} Jobs)",
        "Location: re-link":
            "Standort: neu verkn\u00fcpfen",
        "The location hint is on, but {name} was linked without the location permission. Add esi-location.read_location.v1 to your EVE app and link the character again (Characters).":
            "Der Standort-Hinweis ist an, aber {name} wurde ohne die Standort-Berechtigung verkn\u00fcpft. esi-location.read_location.v1 in deiner EVE-App eintragen und den Charakter neu verkn\u00fcpfen (Characters).",
        "a player structure in {system}":
            "einer Spieler-Struktur in {system}",
        "in space in {system}":
            "im All in {system}",
        "Not at the hub":
            "Nicht am Hub",
        "{name} is at {where}, not at {hub}. Orders you place in the game go where the character is docked \u2013 the prices here are for {hub}.":
            "{name} ist bei {where}, nicht bei {hub}. Orders, die du im Spiel setzt, landen dort, wo der Charakter angedockt ist \u2013 die Preise hier gelten f\u00fcr {hub}.",
        "On (warn when the character is not at the hub)":
            "An (warnen, wenn der Charakter nicht am Hub ist)",
        "Character location":
            "Charakter-Standort",
        "On: next to the character at the top a warning appears when the character is not docked at the selected hub. Needs the scope esi-location.read_location.v1 in your EVE app and re-linking.":
            "An: oben neben dem Charakter erscheint eine Warnung, wenn der Charakter nicht am gew\u00e4hlten Hub angedockt ist. Braucht den Scope esi-location.read_location.v1 in deiner EVE-App und ein Neu-Verkn\u00fcpfen.",
        "Switched on and saved. Add esi-location.read_location.v1 to your EVE app, then re-link your character (Characters tab).":
            "Eingeschaltet und gespeichert. esi-location.read_location.v1 in deiner EVE-App eintragen, dann den Charakter neu verkn\u00fcpfen (Reiter Characters).",
        "Needed for copying the T1 original "
        "(one copy run per attempt).":
            "Wird zum Kopieren des T1-Originals gebraucht "
            "(ein Kopie-Run je Versuch).",
        "not needed \u2013 its minerals are already in stock \u2713":
            "nicht mehr n\u00f6tig \u2013 seine Minerale liegen schon da \u2713",
        "Every mineral this ore was planned for is already "
        "in stock for this plan (reprocessed or bought). "
        "The ore is no longer needed and not on the "
        "shopping list.":
            "Jedes Mineral, f\u00fcr das dieses Erz geplant war, liegt f\u00fcr "
            "diesen Plan schon im Bestand (reprocesst oder gekauft). Das Erz "
            "wird nicht mehr gebraucht und steht nicht auf der Einkaufsliste.",
        "minerals already in stock \u2713": "Minerale schon da \u2713",
        "(running: {n} runs, not assigned to a plan yet)":
            "(l\u00e4uft: {n} Runs, noch keinem Plan zugeordnet)",
        "{n} job(s) assigned by build priority \u2013 check":
            "{n} Job(s) nach Bau-Priorit\u00e4t zugeordnet \u2013 pr\u00fcfen",
        "These jobs were built for an item that more than one plan "
        "needs. The card order (#1, #2 ...) gave them to a plan. If you "
        "built them for another plan, change it here \u2013 saving "
        "confirms them and the button goes away.":
            "Diese Jobs bauten ein Item, das mehrere Pl\u00e4ne brauchen. Die "
            "Kartenreihenfolge (#1, #2 ...) hat sie einem Plan gegeben. Hast du "
            "sie f\u00fcr einen anderen Plan gebaut, \u00e4ndere es hier \u2013 "
            "Speichern best\u00e4tigt sie, und der Knopf verschwindet.",
        "Jobs with a plan already chosen were given out by the card "
        "order (build priority). Change the plan if you built them for "
        "another one \u2013 saving confirms them.":
            "Jobs mit schon gew\u00e4hltem Plan hat die Kartenreihenfolge "
            "(Bau-Priorit\u00e4t) verteilt. \u00c4ndere den Plan, wenn du sie "
            "f\u00fcr einen anderen gebaut hast \u2013 Speichern best\u00e4tigt sie.",
        "\u26a0 No lock: this plan reserves nothing \u2013 "
        "plans below it can use its material despite its number.":
            "\u26a0 Kein Schloss: dieser Plan reserviert nichts \u2013 "
            "Pl\u00e4ne unter ihm k\u00f6nnen sein Material trotz seiner Nummer "
            "verbrauchen.",
        "\u26a0 Looks finished but is not marked as done \u2013 it "
        "keeps its number and its reservation until you mark it done.":
            "\u26a0 Sieht fertig aus, ist aber nicht als erledigt markiert \u2013 "
            "er beh\u00e4lt Nummer und Reservierung, bis du ihn abschlie\u00dft.",
        "Build priority #{n}: plans with a smaller number get stock "
        "and unassigned jobs first. Change it by rearranging the "
        "cards.":
            "Bau-Priorit\u00e4t #{n}: Pl\u00e4ne mit kleinerer Zahl bekommen "
            "Bestand und nicht zugeordnete Jobs zuerst. \u00c4ndern: Karten "
            "umordnen.",
        "Your copies in the hangar have {n} runs each (ESI) \u2013 "
        "every job uses a whole copy.":
            "Deine Kopien im Hangar haben je {n} Runs (ESI) \u2013 "
            "jeder Job verbraucht eine ganze Kopie.",
        "How many runs does ONE of your own BPCs of this product have? "
        "The run planner never puts more than this into a single job.":
            "Wie viele Runs hat EINE deiner eigenen BPCs von diesem Produkt? "
            "Der Runplaner packt nie mehr als das in einen einzelnen Job.",
        "This end product is not invented. On: you build it from a blueprint "
        "COPY with a limited number of runs (below). Off: you own the "
        "original and can run it as often as you like.":
            "Dieses Endprodukt wird nicht erfunden. An: du baust es aus einer "
            "Blaupausen-KOPIE mit begrenzten Runs (daneben). Aus: du besitzt "
            "das Original und kannst beliebig oft bauen.",
        # Schritt 4b: Kopien je Endprodukt.
        "Copies": "Kopien",
        "How many blueprint copies of this end product the plan needs, and "
        "how many runs each one carries. The run planner never puts more "
        "than that into one job.":
            "Wie viele Blaupausen-Kopien dieses Endprodukts der Plan braucht "
            "und wie viele Runs jede davon tr\u00e4gt. Der Runplaner packt nie "
            "mehr als das in einen Job.",
        "Assumed: you own the blueprint (unlimited runs) \u2013 no invention, "
        "no copies needed.":
            "Angenommen: du besitzt die Blaupause (unbegrenzte Runs) \u2013 keine "
            "Invention, keine Kopien n\u00f6tig.",
        "Own copy \u2013 but how many runs one copy carries is unknown. Load "
        "your blueprints or type \u201eRuns/BPC\u201c, otherwise the run planner "
        "cannot limit the jobs.":
            "Eigene Kopie \u2013 wie viele Runs EINE Kopie tr\u00e4gt, ist aber "
            "unbekannt. Blaupausen laden oder \u201eRuns/BPC\u201c eintippen, sonst "
            "kann der Runplaner die Jobs nicht begrenzen.",
        "Several end products \u2013 copies and runs per product are in the "
        "\u201eEnd products\u201c card above.":
            "Mehrere Endprodukte \u2013 Kopien und Runs je Produkt stehen in der "
            "Karte \u201eEndprodukte\u201c oben.",
        # Schritt 5, Entscheid C: Einzelplaene in einem Multi-Bauplan.
        "Belongs to multi build plan {name}":
            "Geh\u00f6rt zum Multi-Bauplan {name}",
        "This plan is built as part of a multi build plan. Open THAT one to "
        "buy and build \u2013 its shopping list already contains this product, "
        "and shared intermediates are counted once.":
            "Dieser Plan wird als Teil eines Multi-Bauplans gebaut. \u00d6ffne "
            "JENEN zum Einkaufen und Bauen \u2013 seine Einkaufsliste enth\u00e4lt "
            "dieses Produkt schon, und geteilte Zwischenprodukte z\u00e4hlen nur "
            "einmal.",
        "Locked: this plan is part of a multi build plan, and that one "
        "already reserves the material. Reserving twice would block the "
        "same stock two times.":
            "Gesperrt: dieser Plan geh\u00f6rt zu einem Multi-Bauplan, und der "
            "reserviert das Material bereits. Zweimal reservieren w\u00fcrde "
            "denselben Bestand doppelt blockieren.",
        "Heads-up: this plan is part of the multi build plan \u201e{name}\u201c \u2013 "
        "buy and build there, otherwise you order the same material twice.":
            "Achtung: dieser Plan geh\u00f6rt zum Multi-Bauplan \u201e{name}\u201c \u2013 "
            "kauf und bau dort, sonst bestellst du dasselbe Material zweimal.",
        "No separate reservation: this plan belongs to the multi build plan "
        "\u201e{name}\u201c and is reserved there.":
            "Keine eigene Reservierung: dieser Plan geh\u00f6rt zum Multi-Bauplan "
            "\u201e{name}\u201c und wird dort reserviert.",
        # Fracht in der Verkaufsliste (emm272, 29.09.2026)
        "Freight {isk} per unit ({n} of {gesamt} units were bought or built "
        "away from this hub, {m3} m\u00b3 \u00d7 {satz} ISK/m\u00b3). The "
        "target price already includes it: +{pct} %.":
            "Fracht {isk} je St\u00fcck ({n} von {gesamt} St\u00fcck wurden nicht an "
            "diesem Hub gekauft oder gebaut, {m3} m\u00b3 \u00d7 {satz} ISK/m\u00b3). Der Zielpreis "
            "enth\u00e4lt sie schon: +{pct} %.",
        "No freight for this item":
            "Keine Fracht f\u00fcr dieses Item",
        "Charge freight for this item again":
            "Fracht f\u00fcr dieses Item wieder berechnen",
        "Freight per m\u00b3. Units you bought away from the active hub get "
        "volume \u00d7 this rate added to their cost; 0 = no freight.":
            "Fracht je m\u00b3. St\u00fcck, die nicht am aktiven Hub gekauft wurden, "
            "bekommen Volumen \u00d7 diesen Satz auf ihre Kosten; 0 = keine Fracht.",
        "Freight {satz} ISK/m\u00b3: applies to {n} item(s) \u2013 only units "
        "bought away from {hub} get it.":
            "Fracht {satz} ISK/m\u00b3: gilt f\u00fcr {n} Item(s) \u2013 nur St\u00fcck, "
            "die nicht in {hub} gekauft wurden, bekommen sie.",
        "Freight off (0 ISK/m\u00b3).":
            "Fracht aus (0 ISK/m\u00b3).",
        "Open build plan \u201e{plan}\u201c (not saved yet)":
            "Offener Bauplan \u201e{plan}\u201c (noch nicht gespeichert)",
        "{n} end products added \u2013 save the plan to keep it.":
            "{n} Endprodukte hinzugef\u00fcgt \u2013 speichere den Plan, um sie zu behalten.",
        'Build from stock':
            'Aus Bestand bauen',
        'BUILD FROM STOCK (BETA)':
            'AUS BESTAND BAUEN (BETA)',
        'How many runs of each of your own blueprints the material in your hangar allows - the same stock rules as the build plan (structures, characters, corp hangar). Material reserved by locked build plans does not count. Missing components may be built from stock too, if you own their blueprint. Rounded up per run, only your blueprint ME - never more runs than really work.':
            'Wie viele Runs jeder eigenen Blaupause das Material im Hangar hergibt - nach denselben Bestandsregeln wie der Bauplan (Strukturen, Charaktere, Corp-Hangar). Material gesperrter Baupläne zählt nicht. Fehlende Komponenten dürfen auch aus dem Bestand gebaut werden, wenn du ihre Blaupause besitzt. Je Run aufgerundet, nur die ME deiner Blaupause - nie mehr Runs, als wirklich gehen.',
        'Only buildable':
            'Nur baubare',
        'Limited by':
            'Begrenzt durch',
        'Builds sub-steps':
            'Baut Vorstufen',
        'Profit total':
            'Gewinn gesamt',
        'From My Blueprints (materials valued at market price). Load My Blueprints once to see it.':
            'Aus Meine Blueprints (Material zum Marktpreis bewertet). Lade Meine Blueprints einmal, um ihn zu sehen.',
        'Loading failed.':
            'Laden fehlgeschlagen.',
        'Loading blueprints and stock …':
            'Lade Blaupausen und Bestand …',
        'blueprint copy runs':
            'Runs der Kopien',
        'Runs of these components are built from stock first.':
            'Diese Komponenten werden zuerst aus dem Bestand gebaut.',
        '{n} blueprints · {k} buildable from stock':
            '{n} Blaupausen · {k} aus Bestand baubar',
        '{n} item types partly used by jobs you just started (not counted)':
            '{n} Item-Arten teils in eben gestarteten Jobs verbraucht (nicht gezählt)',
        '{n} item types partly reserved by locked plans (not counted)':
            '{n} Item-Arten teils von gesperrten Plänen reserviert (nicht gezählt)',
        'profit: load My Blueprints first':
            'Gewinn: zuerst Meine Blueprints laden',
        'Profit unknown - load My Blueprints first.':
            'Gewinn unbekannt - lade zuerst Meine Blueprints.',
        'Nothing matches the filters.':
            'Nichts passt zu den Filtern.',
        '⚠ No build structure linked - no stock counted. Link one under Structures or set stock to Everywhere.':
            '⚠ Keine Bau-Struktur verknüpft - kein Bestand gezählt. Verknüpfe eine unter Strukturen oder stelle den Bestand auf Überall.',
        '⚠ Could not read: {names}':
            '⚠ Nicht lesbar: {names}',
        'Open build plan with {n} units':
            'Bauplan mit {n} Stück öffnen',
        'Report written: {datei}':
            'Bericht geschrieben: {datei}',
        '⚠ Prices are from {scan}, the hub at the top is {hub} – run „Market scan“, then load again.':
            '⚠ Preise stammen von {scan}, oben ist {hub} gewählt – „Markt-Scan“ starten, dann neu laden.',
        'Comparison running \u2026':
            'Vergleich läuft \u2026',
        # Stock locations (emm458)
        'Stock locations':
            'Lagerorte',
        'STOCK LOCATIONS':
            'LAGERORTE',
        'Where the material of your saved, frozen build plans is lying: one card per station or structure, per item the character (or corp hangar) and the container, nested containers included. The game only takes material from the hangar of the character who starts the job - this page shows who has to move what. Counted as needed is only what the runs you have NOT built yet still take. Ship cargo and fittings do not count, like everywhere in Eve MoMa.':
            'Wo das Material deiner gespeicherten, eingefrorenen Baupläne liegt: eine Karte je Station oder Struktur, je Item der Charakter (oder Hangar der Corp) und der Container, auch verschachtelt. Das Spiel nimmt Material nur aus dem Hangar des Charakters, der den Job startet - diese Seite zeigt, wer was verschieben muss. Als Bedarf zählt nur, was die noch NICHT gebauten Runs brauchen. Schiffsladung und Fittings zählen nicht, wie überall in Eve MoMa.',
        "Which plans' material to list. Saved, frozen plans that are not completed. The search below finds any item regardless.":
            'Welcher Pläne Material gelistet wird. Gespeicherte, eingefrorene, nicht abgeschlossene Pläne. Die Suche darunter findet jedes Item unabhängig davon.',
        'Type or paste item names - one per line (a hangar copy with quantities works too)':
            'Item-Namen tippen oder einfügen - einer je Zeile (eine Hangar-Kopie mit Mengen geht auch)',
        'All frozen plans':
            'Alle eingefrorenen Pläne',
        'Expand all':
            'Alle aufklappen',
        'Collapse all':
            'Alle zuklappen',
        'Loading assets of all characters \u2026':
            'Lade Assets aller Charaktere \u2026',
        'in hangar (no container)':
            'im Hangar (kein Container)',
        # Material in offenen Verträgen (emm760)
        'Open contract to {name}':
            'Offener Vertrag an {name}',
        'Open contract':
            'Offener Vertrag',
        'Courier contract (in transit)':
            'Kurier-Vertrag (unterwegs)',
        'Contract (location unknown)':
            'Vertrag (Ort unbekannt)',
        '{n} open contract(s) counted as stock':
            '{n} offene(r) Vertrag/Verträge zählen als Bestand',
        '⚠ contracts of {names} not readable - stock incomplete':
            '⚠ Verträge von {names} nicht lesbar – Bestand unvollständig',
        '⚠ {n} contract(s) without item list - stock incomplete':
            '⚠ {n} Vertrag/Verträge ohne Positionsliste – Bestand unvollständig',
        "⚠ {n} character(s) can't share contracts yet - re-link to count material in contracts":
            '⚠ {n} Charakter(e) geben Verträge noch nicht frei – neu verlinken, damit Material in Verträgen zählt',
        'material in open contracts':
            'Material in offenen Verträgen',
        # Vertrags-Karte in Industry Jobs (emm764)
        'Only OUTSTANDING contracts addressed to you – the ones you still '
        'have to accept. What you issued yourself is waiting on the other '
        'side and is not listed here; Stock locations still counts its '
        'material as stock.':
            'Nur AUSSTEHENDE Verträge an dich – die, die du noch annehmen '
            'musst. Was du selbst ausgestellt hast, wartet auf die '
            'Gegenseite und steht hier nicht; Lagerorte zählt dessen '
            'Material weiterhin als Bestand.',
        'Click to show or hide the contract list':
            'Klicken, um die Vertragsliste ein- oder auszublenden',
        'CONTRACTS TO ACCEPT':
            'VERTRÄGE ANZUNEHMEN',
        '{n} contract(s) waiting for you to accept – counted once each.':
            '{n} Vertrag/Verträge warten auf deine Annahme – jeder einmal gezählt.',
        '{n} in':
            '{n} rein',
        '{n} courier':
            '{n} Kurier',
        'Contracts addressed to this character and still outstanding - he '
        'has to accept them. Already accepted courier runs are not '
        'listed.':
            'Verträge an diesen Charakter, die noch ausstehen – er muss sie '
            'annehmen. Bereits angenommene Kurierfahrten stehen nicht '
            'dabei.',
        'Contracts of {names} not readable.':
            'Verträge von {names} nicht lesbar.',
        "{n} character(s) can't share contracts yet – re-link them.":
            '{n} Charakter(e) geben Verträge noch nicht frei – neu verlinken.',
        'Stock not loaded for: {names} - what is lying there is missing here.':
            'Bestand nicht geladen für: {names} – was dort liegt, fehlt hier.',
        # Suche leeren (emm487)
        'Clear search':
            'Suche leeren',
        'Back to all items – the search filters the cards as long as '
        'text is in the box.':
            'Zurück zu allen Items – die Suche filtert die Karten, solange '
            'Text im Feld steht.',
        # ESI-Fehlerbudget (emm480)
        'ESI error budget used up (420) - CCP is answering nothing right '
        'now. Wait a minute, then press Refresh.':
            'ESI-Fehlerbudget erschöpft (420) – CCP antwortet gerade auf '
            'nichts mehr. Eine Minute warten, dann Refresh drücken.',
        # Karten je Ort (emm461)
        'LOCATIONS':
            'ORTE',
        'ITEMS':
            'ITEMS',
        'MISSING':
            'FEHLT',
        'Material at a location you switch off counts nowhere - not in the shortfall either.':
            'Material an einem abgeschalteten Ort zählt nirgends - auch nicht im Fehlbetrag.',
        '{name} \u00b7 {n} units':
            '{name} \u00b7 {n} Stück',
        '{n} items missing':
            '{n} fehlen',
        '{i} item(s) \u00b7 {n} units':
            '{i} Item(s) \u00b7 {n} Stück',
        # Nicht lose im Hangar (emm770)
        'of which in containers/contracts - unpack first':
            'davon in Containern/Verträgen – erst auspacken',
        'An industry job can only take material that lies LOOSE in the item '
        'hangar. What is in a container (or still in an open contract) has '
        'to be unpacked first - the game does not see it when you start the '
        'job.':
            'Ein Industrie-Job nimmt nur Material, das LOSE im Item-Hangar '
            'liegt. Was in einem Container steckt (oder noch in einem '
            'offenen Vertrag), muss erst ausgepackt werden – beim Start des '
            'Jobs sieht das Spiel es nicht.',
        'missing {n}':
            'es fehlen {n}',
        'Still needed by plans: {b}':
            'Noch gebraucht von den Plänen: {b}',
        '{n} across all tracked locations':
            '{n} über alle erfassten Orte',
        'Nothing your plans still need lies here.':
            'Hier liegt nichts, was deine Pläne noch brauchen.',
        '{n} item(s) covered by jobs not yet assigned':
            '{n} Material(ien) durch noch nicht zugeordnete Jobs gedeckt',
        '{n} job(s) assigned automatically':
            '{n} Job(s) automatisch zugeordnet',
        '\u26a0 {n} job(s) belong to no plan - assign them':
            '\u26a0 {n} Job(s) gehören keinem Plan – bitte zuordnen',
        'Industry jobs not loaded - runs you have already built are missing here.':
            'Industrie-Jobs nicht geladen – schon gebaute Runs fehlen hier.',
        'ownership not loaded for: {names} – press Refresh':
            'Besitz nicht geladen für: {names} – bitte Refresh drücken',
        '⚠ Blueprints not loaded for: {names} – what they own is missing here.':
            '⚠ Blaupausen nicht geladen für: {names} – was sie besitzen, fehlt hier.',
        # emm745 / emm1579: kurz, und es sagt, WANN es sich klaert.
        '{name}: {jetzt} instead of {vor} stacks':
            '{name}: {jetzt} statt {vor} Stapel',
        '({n} fewer at {ort})':
            '({n} weniger in {ort})',
        'Normal if you moved, sold, stacked or used items.':
            'Normal, wenn du Sachen verschoben, verkauft, gestapelt oder '
            'verbraucht hast.',
        'Items handed to another character show up there in about {min} min.':
            'Sachen f\u00fcr einen anderen Charakter erscheinen dort in etwa '
            '{min} min.',
        'Items handed to another character show up there within about an '
        'hour.':
            'Sachen f\u00fcr einen anderen Charakter erscheinen dort '
            'innerhalb von etwa einer Stunde.',
        'If you did nothing, EVE may have sent an incomplete list \u2013 '
        'refresh in an hour and check before you buy.':
            'Hast du nichts gemacht, hat EVE vielleicht eine '
            'unvollst\u00e4ndige Liste geschickt \u2013 in einer Stunde '
            'aktualisieren und vor dem Kauf pr\u00fcfen.',
        "That's right":
            "Stimmt so",
        'The new number is correct (moved, sold, used \u2026) \u2013 hide '
        'this note.':
            'Die neue Zahl stimmt (verschoben, verkauft, verbraucht \u2026) '
            '\u2013 Hinweis ausblenden.',
        '\u26a0 INCOMPLETE DATA - do not buy from this list!':
            '\u26a0 UNVOLLSTÄNDIGE DATEN – kauf nichts von dieser Liste!',
        'Structure (no docking access) \u00b7 #{id}':
            'Struktur (kein Andockrecht) \u00b7 #{id}',
        'Not at any tracked location':
            'An keinem erfassten Ort',
        'tracked':
            'erfasst',
        'searched':
            'gesucht',
        'still needed by your plans':
            'noch von deinen Plänen gebraucht',
        "What your build plans still have to buy - the same numbers as the Shopping list. What a plan builds itself is not counted here; for that, see its run planner.":
            "Was deine Baupl\u00e4ne noch kaufen m\u00fcssen \u2013 dieselben Zahlen wie in der Shopping list. Was ein Plan selbst baut, z\u00e4hlt hier nicht; das steht in seinem Run planner.",
        "already covered by jobs and finished parts":
            "schon gedeckt durch Jobs und fertige Teile",
        "in the hangar, but reserved, already in use or with a character without a build role":
            "liegt im Hangar, ist aber reserviert, schon verplant oder bei einem Charakter ohne Bau-Rolle",
        'not enough across all characters':
            'zu wenig über alle Charaktere',
        '{n} location(s) switched off':
            '{n} Ort(e) abgeschaltet',
        'Search for this item':
            'Nach diesem Item suchen',
        'All off':
            'Alle aus',
        'Copy shopping list':
            'Einkaufsliste kopieren',
        "Everything that is really missing across ALL listed plans, as Name<TAB>quantity for EVE's multibuy. Only material your plans BUY - anything they build themselves stays out, so you never buy what you are about to produce. Your saved shopping list is not touched.":
            'Alles, was über ALLE gelisteten Pläne wirklich fehlt, als Name<TAB>Menge für EVEs Multibuy. Nur Material, das deine Pläne KAUFEN - was sie selbst bauen, bleibt draußen, damit du nie kaufst, was du gerade produzierst. Deine gespeicherte Einkaufsliste bleibt unberührt.',
        'Nothing is missing \u2013 nothing to buy.':
            'Es fehlt nichts \u2013 nichts zu kaufen.',
        "{n} materials copied for EVE's multibuy.":
            '{n} Materialien für EVEs Multibuy kopiert.',
        'Switch every location on - or, when all are on, off at once.':
            'Alle Orte einschalten - oder, wenn alle an sind, auf einmal aus.',
        # "Where is it?" (emm459)
        'Where is it? (Stock locations)':
            'Wo liegt es? (Lagerorte)',
        'Where is the blueprint? (Stock locations)':
            'Wo liegt die Blaupause? (Lagerorte)',
        # ---- Market Stocks (emm824) ----------------------------------
        'Where your doctrines are SOLD and stock is measured. Usually a player structure (e.g. a Keepstar) - NPC hubs work too. Kept separate from the global trading place on purpose.':
            'Wo deine Doctrinen VERKAUFT werden und der Bestand gemessen wird. Meist eine Spielerstruktur (z. B. eine Keepstar) - NPC-Hubs gehen auch. Bewusst getrennt vom globalen Handelsplatz.',
        'Fetch market':
            'Markt abrufen',
        'no data yet - press „Fetch market“':
            'noch keine Daten - „Markt abrufen“ drücken',
        'Buyable up to':
            'Kaufbar bis',
        'Sell orders count as buyable only up to Jita price plus this margin. Without a cap a single order at 50x price would make a doctrine look covered. Jita is the reference most of EVE uses as the normal price.':
            'Sell-Orders zählen nur bis Jita-Preis plus diesem Aufschlag als kaufbar. Ohne Deckel ließe eine einzelne Order zum 50-fachen Preis eine Doctrine gedeckt aussehen. Jita ist die Referenz, die fast ganz EVE als Normalpreis nutzt.',
        'over Jita':
            'über Jita',
        'Full at':
            'Voll bei',
        'A doctrine counts as 100% when this many COMPLETE ships are buyable. Every item scales with its own quantity per fit: 250 ships with 100 rounds each means 25,000 rounds, not 250. New doctrines start with this target; each doctrine can override it.':
            "Eine Doctrine gilt als 100 %, wenn so viele KOMPLETTE Schiffe kaufbar sind. Jedes Item skaliert mit seiner Menge je Fit: 250 Schiffe mit je 100 Schuss heißen 25'000 Schuss, nicht 250. Neue Doctrinen starten mit diesem Ziel; jede kann es überschreiben.",
        'complete ships':
            'komplette Schiffe',
        'RULES':
            'REGELN',
        'on book':
            'im Buch',
        'missing':
            'fehlt',
        'note':
            'Hinweis',
        # emm919: der Reiter heisst "Doctrines" statt "Market Stocks".
        'Doctrines':
            'Doctrinen',
        'Copy fit':
            'Fit kopieren',
        "Copies this ship's fit in EFT format. In EVE: fitting window, Import & Export, Import from clipboard - then simulate it.":
            'Kopiert das Fit dieses Schiffs im EFT-Format. In EVE: Fitting-Fenster, Import & Export, aus der Zwischenablage importieren - dann simulieren.',
        'This ship was added before fits were kept. Open its edit dialog and paste the fit once more.':
            'Dieses Schiff kam dazu, bevor Fits aufgehoben wurden. Öffne seinen Bearbeiten-Dialog und füge das Fit noch einmal ein.',
        'Fit copied - in EVE: fitting window, import from clipboard.':
            'Fit kopiert - in EVE: Fitting-Fenster, aus der Zwischenablage importieren.',
        'Paste ship fit from clipboard':
            'Schiffs-Fit aus der Zwischenablage',
        'Build faction items myself (LP blueprints)':
            'Faction-Items selbst bauen (LP-Blaupausen)',
        'Some players bought faction blueprints with loyalty points. ON: faction items go into the build plan too (only those that actually have a recipe). OFF: faction items stay on the buy side.':
            'Manche haben Faction-Blaupausen über Loyalitätspunkte gekauft. AN: Faction-Items gehen mit in den Bauplan (nur die, die wirklich ein Rezept haben). AUS: Faction-Items bleiben auf der Kaufseite.',
        'No fit header found - the first line must look like [Rifter, My Fit].':
            'Keine Fit-Kopfzeile gefunden - die erste Zeile muss aussehen wie [Rifter, Mein Fit].',
        'Unknown names (need a market scan first?): {namen}':
            'Unbekannte Namen (fehlt erst ein Market scan?): {namen}',
        '{n} fit(s) recognised, all names resolved.':
            '{n} Fit(s) erkannt, alle Namen aufgelöst.',
        'Unnamed doctrine':
            'Doctrine ohne Namen',
        'Delete ship?':
            'Schiff löschen?',
        'Remove ship „{name}“ from its doctrine? The saved fit is lost.':
            'Schiff „{name}“ aus seiner Doctrine entfernen? Der gespeicherte Fit geht verloren.',
        'Pick a trade hub first.':
            'Wähle zuerst einen Handelsplatz.',
        'Paste a doctrine first - there is nothing to measure yet.':
            'Füge zuerst eine Doctrine ein - noch gibt es nichts zu messen.',
        'fetching…':
            'ruft ab…',
        'fetch failed: {err}':
            'Abruf fehlgeschlagen: {err}',
        '{name}: data {m} min old':
            '{name}: Daten {m} min alt',
        '{o} doctrine(s) · {d} ship(s) · {i} distinct item(s)':
            '{o} Doctrine(n) · {d} Schiff(e) · {i} verschiedene Items',
        'Buyable = sell orders at the hub up to Jita + {pct} %. A doctrine is full at its target of complete ships; every item scales with its quantity per fit. Unknown names and items without a Jita price are flagged on their rows.':
            'Kaufbar = Sell-Orders am Platz bis Jita + {pct} %. Eine Doctrine ist voll bei ihrem Ziel an kompletten Schiffen; jedes Item skaliert mit seiner Menge je Fit. Unbekannte Namen und Items ohne Jita-Preis sind an ihren Zeilen markiert.',
        '{fits} of {ziel} complete ships buyable - the scarcest item decides. 95% of the positions are worth nothing if the ammo is missing.':
            '{fits} von {ziel} kompletten Schiffen kaufbar - das knappste Item entscheidet. 95 % der Positionen nützen nichts, wenn die Munition fehlt.',
        '{n} fit(s)':
            '{n} Fit(s)',
        '{n} item(s) not on the market at all':
            '{n} Item(s) gar nicht am Markt',
        '{n} item(s) without a Jita price (counted uncapped)':
            '{n} Item(s) ohne Jita-Preis (ungedeckelt gezählt)',
        'Untick fully covered':
            'Voll gedeckte abwählen',
        'Unticks every position that is already at 100% - what is left ticked is exactly your remaining work. You can still tick/untick every row by hand.':
            'Wählt jede Position ab, die schon bei 100 % steht - angehakt bleibt genau deine Restarbeit. Jede Zeile lässt sich weiter von Hand an- und abwählen.',
        'stock %':
            'Bestand %',
        'Missing quantity times the Jita price - what filling the gap costs if you simply bought it.':
            'Fehlende Stückzahl mal Jita-Preis - was das Auffüllen kostet, wenn man einfach kauft.',
        'not on the market at all':
            'gar nicht am Markt',
        'offers exist, but above Jita + cap':
            'Angebote da, aber über Jita + Deckel',
        'no Jita price - counted uncapped':
            'kein Jita-Preis - ungedeckelt gezählt',
        'New multi build plan from ticked positions':
            'Neuer Multi-Bauplan aus den angehakten Positionen',
        'Edit ship…':
            'Schiff bearbeiten…',
        'Faction items: build myself':
            'Faction-Items: selbst bauen',
        'Faction items: buy only':
            'Faction-Items: nur kaufen',
        'Delete ship':
            'Schiff löschen',
        '(faction, set to buy)':
            '(Faction, steht auf kaufen)',
        '(no recipe - buy only)':
            '(kein Rezept - nur kaufen)',
        'Nothing ticked is missing - there is nothing to build.':
            'Von den angehakten fehlt nichts - es gibt nichts zu bauen.',
        'No region history known for this item - no number is invented.':
            'Keine Regions-Historie zu diesem Item bekannt - es wird keine Zahl erfunden.',
        # ---- Transactions: noch im Verkauf + Open (emm825) ----
        "Still selling":
            "Noch im Verkauf",
        'Of this item, how much is still sitting in your own open SELL orders - the answer to ‚did I sell everything, or do I still have to attend to it?‘. Counts the characters shown by the filter. The number is as fresh as the last order fetch (see the line below the table), not live.':
            'Wie viel von diesem Item noch in deinen eigenen offenen VERKAUFS-Orders liegt - die Antwort auf ‚habe ich alles verkauft, oder muss ich da noch ran?‘. Gezählt werden die Charaktere, die der Filter zeigt. Die Zahl ist so frisch wie der letzte Order-Abruf (siehe Zeile unter der Tabelle), nicht live.',
        "Still buying":
            "Noch im Kauf",
        'Of this item, how much is still open in your own BUY orders. Empty: there never was a buy order for it. 0: there was one and nothing is open any more. As fresh as the last order fetch.':
            'Wie viel von diesem Item noch in deinen eigenen KAUF-Orders offen ist. Leer: daf\u00fcr gab es nie eine Kauf-Order. 0: es gab eine, jetzt ist nichts mehr offen. So frisch wie der letzte Order-Abruf.',
        "\u201aStill selling\u2018 from your orders, {m} min old.":
            "\u201aNoch im Verkauf\u2018 aus deinen Orders, {m} min alt.",
        "\u201aStill selling\u2018 from your orders, {h} h old \u2013 press Refresh for a fresh count.":
            "\u201aNoch im Verkauf\u2018 aus deinen Orders, {h} h alt \u2013 f\u00fcr eine frische Zahl auf Aktualisieren dr\u00fccken.",
        "\u201aStill selling\u2018 is empty until your orders have been fetched once (Refresh).":
            "\u201aNoch im Verkauf\u2018 bleibt leer, bis deine Orders einmal abgerufen wurden (Aktualisieren).",
    },
}

_aktuell = "en"


def aktuelle_sprache():
    return _aktuell


def sprache_setzen(code):
    """Sprache umschalten. Unbekannte Codes fallen auf Englisch zurück -
    lieber die Standardsprache als eine halb leere Oberfläche."""
    global _aktuell
    _aktuell = code if code in SPRACHEN else "en"
    return _aktuell


def t(text):
    """Übersetzt EINEN Anzeigetext. Fehlt der Eintrag, bleibt Englisch."""
    if _aktuell == "en":
        return text
    return KATALOG.get(_aktuell, {}).get(text, text)


def fehlende(sprache):
    """Welche Schlüssel hat diese Sprache noch nicht? Für die Prüfungen -
    damit eine Lücke auffällt, statt still englisch durchzurutschen."""
    _da = set(KATALOG.get(sprache, {}))
    _alle = set()
    for _s in KATALOG.values():
        _alle |= set(_s)
    return sorted(_alle - _da)
