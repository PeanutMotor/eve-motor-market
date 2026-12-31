"""Gefuehrte Tour durch EVE-MoMa (Sitzung 17, Nutzer-Auftrag).

WARUM EIN EIGENES FENSTER UND KEIN MODALER DIALOG: der Nutzer soll waehrend
der Tour WEITERARBEITEN koennen - "damit man nebenbei gleichzeitig das Tool
einrichtet", also Charaktere verlinken und Strukturen anlegen. Ein modaler
Dialog wuerde genau das verhindern.

AUFBAU (mit dem Nutzer abgestimmt):
  * kleines Fenster neben dem Element, um das es geht; das Element bekommt
    einen farbigen Rahmen
  * kurze Saetze, hoechstens 150 Zeichen - "keine Textueberflutung"
  * Schrittzaehler ("5 / 15"), Knoepfe Zurueck / Weiter / Abbrechen
  * zwei Zweige: Trading und Industrie; am Ende wird der andere angeboten
  * jederzeit abbrechbar und ueber den Knopf links unten neu startbar
"""

from PySide6.QtCore import QPoint, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPushButton,
                               QTabWidget, QVBoxLayout, QWidget)

from ..sprache import t
from . import cockpit, icons, theme
from .cockpit import HoloKarte


def lage_am_hilfe_knopf(links, oben, breite, hoehe, popup_breite,
                        fenster=None):
    """Wo das Popup einer Hilfe-Tour steht, wenn der Schritt kein eigenes
    Element hat (emm1363, Nutzer 11.12.2026: "das ? Button ist oben rechts,
    das tooltip popup erscheint aber unten links, bitte etwas
    zusammenfuegen"): direkt UNTER dem "?"-Knopf, rechte Kante an rechter
    Kante - der Knopf sitzt meist am rechten Rand, das Popup waechst also
    nach links ins Fenster. Bildschirm-Koordinaten, rein."""
    # (emm1365) SITZT DER KNOPF IN DER LINKEN FENSTERHAELFTE (Daytrade,
    # Swing, Regional, My blueprints), waechst das Popup nach RECHTS -
    # sonst laege es ueber der linken Leiste. `fenster` = (links, breite)
    # des Fensters; ohne Angabe bleibt es bei "rechte Kante an rechter".
    if fenster is not None and (int(links) + int(breite) // 2
                                < int(fenster[0]) + int(fenster[1]) // 2):
        return (int(links), int(oben) + int(hoehe) + 8)
    return (int(links) + int(breite) - int(popup_breite),
            int(oben) + int(hoehe) + 8)


def lage_neben_leiste(zweig, leiste_links, leiste_breite, eintrag_oben,
                      popup_breite):
    """Wo das Popup der Tour einer SEITENLEISTE steht (emm1489): NEBEN der
    Leiste, auf Hoehe des Eintrags, von dem gerade die Rede ist - unter dem
    Eintrag laege es ueber den naechsten Eintraegen. Linke Leiste
    ("help:sidebar") -> rechts daneben, rechte Industrie-Leiste
    ("help:rail") -> links daneben. Andere Touren -> None. Rein."""
    if zweig == "help:sidebar":
        return (int(leiste_links) + int(leiste_breite) + 12, int(eintrag_oben))
    if zweig == "help:rail":
        return (int(leiste_links) - int(popup_breite) - 12, int(eintrag_oben))
    return None


def lage_bei_grossem_element(ax, ay, aw, ah, b, h, f_links, f_unten):
    """Wo das Popup einer Hilfe-Tour steht, wenn UNTER dem Element kein
    Platz im Fenster ist (emm1365, gemessen: bei Listen, Kartenfeldern und
    Seitenleisten stand es am unteren Fensterrand, 9 Schritte).

    * kleines Element am unteren Rand -> DARUEBER;
    * breites, hohes Element (Liste) -> IN seine untere rechte Ecke;
    * schmales, hohes Element (Seitenleiste) -> links DANEBEN, unten
      buendig - es deckt nicht zu, wovon es spricht.
    Bildschirm-Koordinaten, rein. a* = Element, b/h = Popup, f_* = Fenster."""
    ax, ay, aw, ah, b, h = (int(v) for v in (ax, ay, aw, ah, b, h))
    if ah < h + 24:
        return (ax, ay - h - 8)
    y = max(ay, min(ay + ah, int(f_unten)) - h - 12)
    if aw >= b + 24:
        return (ax + aw - b - 12, y)
    if ax - b - 12 >= int(f_links):
        return (ax - b - 12, y)
    return (ax + aw + 12, y)        # am linken Rand: rechts daneben


def rahmen_um(widget):
    """Rechteck des Leucht-Rahmens in Fenster-Koordinaten: 3 px um das
    Element - und nur um den Teil, der zu SEHEN ist (emm1683). Ein langes
    Kartenfeld steckt in einem Rollbereich; der Rahmen lief sonst ueber
    Spalte, Kopfzeile und Fensterrand hinaus."""
    from PySide6.QtCore import QRect
    from PySide6.QtWidgets import QAbstractScrollArea
    oben = widget.window()
    r = QRect(widget.mapTo(oben, QPoint(0, 0)), widget.size())
    p = widget.parentWidget()
    while p is not None and p is not oben:
        if isinstance(p, QAbstractScrollArea):
            v = p.viewport()
            s = r.intersected(QRect(v.mapTo(oben, QPoint(0, 0)), v.size()))
            if not s.isEmpty():
                r = s
            elif v.isVisible() and v.height() > 0:
                # weggerollt (emm1697): der Rahmen lag sonst quer ueber
                # fremden Karten - gemessen im 1000er Bauplan-Fenster, wo ein
                # Schritt auf zwei Karten der Spalte zeigt
                return QRect()
        p = p.parentWidget()
    return r.adjusted(-3, -3, 3, 3)


def schritte(zweig):
    """Die Schrittfolge eines Zweigs.

    Jeder Schritt: (Widget-Name, Ueberschrift, Text, Tab-Schluessel,
    Warte-Bedingung). Solange eine Bedingung nicht erfuellt ist, bleibt
    "Weiter" gesperrt - an dieser Stelle soll der Nutzer wirklich etwas TUN
    (Nutzer, Sitzung 17). Der Widget-Name wird erst beim Anzeigen
    aufgeloest - fehlt das Widget, wird der Schritt trotzdem gezeigt, nur
    ohne Rahmen. So bricht die Tour nie ab, bloss weil ein Reiter noch nicht
    gebaut ist.
    """
    # (emm1358) HILFE-TOUREN "help:<Seite>" - der "?"-Knopf einer Seite
    # (Nutzer 11.12.2026: "ueberall ein '?' Button ... ein kleines Popup
    # auch mit weiter/Abbrechen ... soll es wie im Tutorial Dinge und
    # Buttons aufblinken lassen"; zuerst My build plans: "erklaert einem
    # was Bauplaene sind und zeigt und erklaert kurz jeden button ausser
    # logische sachen wie open delete"). Dieselbe Bauart wie die grosse
    # Tour; "plan:<teil>" meint ein Element der ersten Plan-Karte.
    if zweig == "help:buildplan":
        return [
            # (emm1784, Nutzer 28.12.2026: "damit er schritt fuer schritt den
            # Bauplan erklaert auch von anfang an dass man der Checkliste folgen
            # soll und diese einem bis zum ende des Bauplans durchfuehrt ...
            # kurz und einfach"): erst die Checkliste, dann jeder Tab in ihrer
            # Reihenfolge, zuletzt "Done".
            ("bd:dialog",
             t("The build plan"),
             t("From the blueprint to the finished product. This help shows you every step in the right order."),
             None, None),
            (("bd:tab:" + t("Recipe structure"), "_bd_cl_karte"),
             t("Follow the checklist"),
             t("It guides you tab by tab to the end of the build plan. Amber points are open: click one and MoMa shows you where to set it."),
             None, None),
            (("bd:tab:" + t("Recipe structure"), "_bd_cl_karte"),
             t("Make every point green"),
             t("\u201eKeep it\u201c accepts what is already set. When all points are green, \u201eNext\u201c takes you to the next tab."),
             None, None),
            (("bd:tab:" + t("Recipe structure"), "_bd_auto_plan_cb"),
             t("Auto build plan"),
             t("The shortcut: it sets up the whole plan in one go. You still save, freeze and buy yourself."),
             None, None),
            (("bd:tab:" + t("Recipe structure"), "_bd_karte_bauenkaufen", "_bd_karte_tiefe"),
             t("Build or buy?"),
             t("Decides what you make yourself. 'Production depth' switches whole stages at once."),
             None, None),
            (("bd:tab:" + t("Recipe structure"), "bd:card:" + t("Reprocessing"), "bd:fracht"),
             t("Reprocessing and freight"),
             t("Do you buy ore and refine it yourself? What does hauling cost? Both change your profit."),
             None, None),
            (("bd:tab:" + t("Recipe structure"), "_bd_multi_klapp"),
             t("End products"),
             t("Opens the list of end products, on every tab: quantity, ME/TE, cost and profit per unit."),
             None, None),
            (("bd:tab:" + t("Invention"), "_bd_inv_auto_cb"),
             t("Invention"),
             t("Only for T2. Pick a decryptor in \u201eAuto-Decryptor\u201c \u2013 it also shares the invention jobs out over your characters."),
             None, None),
            (("bd:tab:" + t("Invention"),),
             t("If inventions fail"),
             t("The plan stays as it is until all inventions are delivered. Then it adds what is missing, and the run planner warns you."),
             None, None),
            (("bd:tab:" + t("Blueprints"), "_bd_bp_kauf_btn"),
             t("Blueprints"),
             t("Which blueprints the plan uses and which are missing. \u201eBuy Missing Blueprints\u201c copies the ones you lack."),
             None, None),
            ("bd:tab:" + t("Materials"),
             t("Materials"),
             t("Every material of the plan: what you own, what is missing and what you build yourself."),
             None, None),
            # (emm1428) VOR dem Einkauf: erst einfrieren, dann kaufen.
            (("_bd_save_btn", "_bd_frozen_btn"),
             t("Save and freeze"),
             t("Freeze before you buy: prices and quantities stay fixed. A frozen plan cannot be changed until you unfreeze it."),
             None, None),
            ("_bd_mat_copy_btn",
             t("Create a shopping list"),
             t("Click \u201eCreate shopping list\u201c, then \u201eCopy for Multibuy (sell orders)\u201c and paste it into the Multibuy window in EVE."),
             None, None),
            ("bd:tab:" + t("Run planner"),
             t("Run planner"),
             t("Start the jobs from top to bottom. Click a name or a runs button: it is copied and you paste it in EVE."),
             None, None),
            ("bd:tab:" + t("Run planner"),
             t("Blue and green dots"),
             t("Blue: EVE shows the job as started. Green: it is finished. EVE reports this up to 5 minutes late."),
             None, None),
            ("_bd_karte_charaktere",
             t("Build characters"),
             t("Tick who may do what: End, Comp, React, Inv, Copy. Only ticked characters get jobs."),
             None, None),
            ("_bd_details_toggle",
             t("Cost and profit"),
             t("\u201eDetails\u201c shows where the build cost comes from. Click Build cost or Total profit at the top for the figures per unit."),
             None, None),
            (None,
             t("Everything delivered?"),
             t("Then the plan is finished: click \u201eDone\u201c on its card in \u201eMy build plans\u201c. Open this help again any time with the \u201e?\u201c button."),
             None, None),
        ]
    if zweig == "help:daytrade":
        return [
            (None,
             t("Daytrade"),
             t("Buy and sell at the SAME station: you profit from the gap between buy and sell orders."),
             None, None),
            (("d_mode", "d_preset"),
             t("Strategy and presets"),
             t("The two dropdowns decide WHAT is searched for. Start with a preset - it sets all the filters for you."),
             None, None),
            ("_d_filter_card",
             t("Fine filters"),
             t("Open them only to tune a preset. Most important: \u201eMin profit/day\u201c = profit per unit \u00d7 daily volume."),
             None, None),
            (("deals_btn", "g_hub"),
             t("Load deals"),
             t("Nothing loads without a hub: the list is built for the hub selected at the top."),
             None, None),
            ("deals_table",
             t("The list"),
             t("Ranked by rating. \u201eTradability\u201c says how reliably an item trades daily on both sides; 60+ is ideal."),
             None, None),
            ("deal_status",
             t("Nothing found?"),
             t("This line counts the hits. Hover the \u24d8: it tells which filter removed how many items."),
             None, None),
            ("_beste_karte_day",
             t("Best deals per day"),
             t("Only deals with a good rating, tradability, volume and margin. A click takes you to the deal and selects it."),
             None, None),
            ("_wagen_karte_day",
             t("Into the shopping list"),
             t("Right-click an item \u2192 \u201e\u2192 Shopping list\u201c. Quantity and \u201eAdd to shopping list\u201c are on the right."),
             None, None),
            (None,
             t("That is this page"),
             t("Open this help again any time with the \u201e?\u201c button."),
             None, None),
        ]
    if zweig == "help:swing":
        return [
            (None,
             t("Swing Trade"),
             t("Buy low now, sell later when the price returns to normal. Needs patience, not a second station."),
             None, None),
            (("h_mode", "h_preset"),
             t("Strategy and presets"),
             t("Same idea as in Daytrade: the preset sets the filters. Here they look for prices that dropped below their usual level."),
             None, None),
            ("_h_filter_card",
             t("Fine filters"),
             t("They set how far below its normal price an item must be and what it must earn per day when it recovers."),
             None, None),
            (("hold_btn", "g_hub"),
             t("Load deals"),
             t("Same here: without a hub selected at the top nothing is loaded."),
             None, None),
            ("hold_table",
             t("The list"),
             t("Candidates to buy now and hold. The expected profit assumes the price returns to its normal level."),
             None, None),
            ("hold_status",
             t("Nothing found?"),
             t("This line counts the hits. Hover the \u24d8: it tells which filter removed how many items."),
             None, None),
            ("_beste_karte_swing",
             t("Best deals"),
             t("Only deals with a good rating, tradability, volume and margin. A click takes you to the deal and selects it."),
             None, None),
            ("_wagen_karte_swing",
             t("Into the shopping list"),
             t("Right-click an item \u2192 \u201e\u2192 Shopping list\u201c. Quantity and \u201eAdd to shopping list\u201c are on the right."),
             None, None),
            (None,
             t("That is this page"),
             t("Open this help again any time with the \u201e?\u201c button."),
             None, None),
        ]
    if zweig == "help:regional":
        return [
            (None,
             t("Regional Trading"),
             t("Buy in one region, sell in another. You can enter your own freight cost per m\u00b3 - the profit is calculated after it."),
             None, None),
            (("rg_src", "rg_tgt"),
             t("Two hubs instead of one"),
             t("Different from the other two: here you pick where you BUY and where you SELL. The hub at the top is not used."),
             None, None),
            ("_rg_fracht_card",
             t("Freight"),
             t("Enter what hauling costs you per m\u00b3 and your cargo size. The profit is shown after freight."),
             None, None),
            (("rg_mode", "rg_preset"),
             t("Sale type and strategy"),
             t("Sell order = higher price, with broker fee. Immediate = straight into buy orders. The strategy sets the filters."),
             None, None),
            (("rg_buyer", "rg_seller"),
             t("Who buys, who sells"),
             t("The character who buys and the one who sells - their skills set the fees. The same character twice is fine."),
             None, None),
            ("_rg_filter_card",
             t("Fine filters"),
             t("Minimum margin, profit and demand at the destination. A strategy sets them all at once."),
             None, None),
            ("rg_go",
             t("Load deals"),
             t("Loads the order books of the two hubs and compares them."),
             None, None),
            ("rg_table",
             t("The list"),
             t("Every row is an item to haul, with the profit after freight and fees."),
             None, None),
            ("rg_status",
             t("Nothing found?"),
             t("This line counts the hits. Hover the \u24d8: it tells which filter removed how many items."),
             None, None),
            ("_beste_karte_region",
             t("Best deals per day"),
             t("Only deals with a good rating, tradability, volume and margin. A click takes you to the deal and selects it."),
             None, None),
            ("_wagen_karte_region",
             t("Into the shopping list"),
             t("Right-click an item \u2192 \u201e\u2192 Shopping list\u201c. Quantity and \u201eAdd to shopping list\u201c are on the right."),
             None, None),
            (None,
             t("That is this page"),
             t("Open this help again any time with the \u201e?\u201c button."),
             None, None),
        ]
    if zweig == "help:blueprints":
        return [
            (None,
             t("My blueprints"),
             t("All blueprints your linked characters own, with build cost, sale price and profit per unit."),
             None, None),
            ("bp_refresh_btn",
             t("Load blueprints"),
             t("Reads your blueprints from EVE. A blueprint in a running job shows \u201ein job\u201c and does not count as available."),
             None, None),
            (("bp_cb_end", "bp_cb_comp", "bp_cb_react", "bp_cb_bpo", "bp_cb_bpc"),
             t("What you see"),
             t("Which kind of blueprint: end products, components, reactions, originals and copies."),
             None, None),
            (("bp_cb_invent", "bp_cb_missing", "bp_cb_profit", "bp_cb_frei", "bp_cb_bauort"),
             t("Filters"),
             t("The first two add blueprints: T2 you can invent, and ones you do not own. The other three hide some."),
             None, None),
            ("bp_table",
             t("The list"),
             t("Click a column header to sort. Right-click a blueprint \u2192 \u201eNew build plan\u201c."),
             None, None),
            ("bp_legende",
             t("Legend"),
             t("What the colours in the list mean. Click one to show only those rows, click again to go back."),
             None, None),
            (None,
             t("That is this page"),
             t("Open this help again any time with the \u201e?\u201c button."),
             None, None),
        ]
    if zweig == "help:structures":
        return [
            (None,
             t("Structures"),
             t("The places you build in. Their rigs, tax and system index count in every build plan."),
             None, None),
            ("_struct_add_btn",
             t("Add structure"),
             t("Enter each place you build in once \u2013 it is then available in every build plan."),
             None, None),
            ("_struct_link_btn",
             t("Find locations and link all"),
             t("Finds the real EVE structures in your assets and orders. Only then the material lying there counts in the build plan."),
             None, None),
            ("_struct_zuweis_box",
             t("Which structure for which activity?"),
             t("Pick a structure per activity, or leave it on auto: then the best one per build plan is used."),
             None, None),
            (None,
             t("That is this page"),
             t("Open this help again any time with the \u201e?\u201c button."),
             None, None),
        ]
    if zweig == "help:jobs":
        return [
            (None,
             t("Industry jobs"),
             t("All linked characters: busy and free job slots, and every running job with its remaining time."),
             None, None),
            ("_jobs_summe_box",
             t("The tiles"),
             t("Slots per activity over all characters, and what is ready to deliver. Click a tile to list those jobs."),
             None, None),
            ("_jobs_raster",
             t("One card per character"),
             t("Its jobs: what they build and how long they still take. A finished job keeps its slot until you deliver it."),
             None, None),
            ("_jobs_panel",
             t("Characters"),
             t("Switch off the characters you do not want to see here."),
             None, None),
            ("_jobs_refresh_btn",
             t("Refresh"),
             t("Reads the jobs from EVE again."),
             None, None),
            (None,
             t("That is this page"),
             t("Open this help again any time with the \u201e?\u201c button."),
             None, None),
        ]
    if zweig == "help:stock":
        return [
            (None,
             t("Stock locations"),
             t("Where the material of your saved, frozen build plans is lying: one card per station or structure."),
             None, None),
            ("_lager_plan_cb",
             t("Which plans"),
             t("Choose whose material is listed: saved, frozen plans that are not completed."),
             None, None),
            ("_lager_summe_box",
             t("The tiles"),
             t("Locations, items and what is still missing, counted over the listed plans."),
             None, None),
            ("_lager_raster",
             t("The cards"),
             t("Per item: which character or corp hangar has it, and in which container. EVE only uses the hangar of whoever starts the job."),
             None, None),
            ("_lager_suche",
             t("Search"),
             t("Type or paste item names, one per line. Finds any item, not only plan material."),
             None, None),
            ("_lager_panel",
             t("Locations"),
             t("Material at a location you switch off counts nowhere. \u201eOnly build structures (like plan)\u201c switches on exactly your linked structures."),
             None, None),
            ("_lager_kauf_btn",
             t("Copy shopping list"),
             t("Everything really missing across all listed plans, for EVE's Multibuy. Only material your plans buy."),
             None, None),
            (None,
             t("That is this page"),
             t("Open this help again any time with the \u201e?\u201c button."),
             None, None),
        ]
    if zweig == "help:assets":                            # emm1683
        return [
            (None,
             t("Assets"),
             t("Everything your linked characters own, one card per character."),
             None, None),
            ("_as_raster",
             t("The cards"),
             t("Click a station or structure to see what is lying there."),
             None, None),
            ("as_search",
             t("Search"),
             t("Type an item name: only characters and places that hold it stay visible."),
             None, None),
            ("_as_panel",
             t("Characters"),
             t("Switch off the characters you do not want to see here."),
             None, None),
            ("_as_refresh_btn",
             t("Refresh"),
             t("Reads the assets from EVE again."),
             None, None),
            (None,
             t("That is this page"),
             t("Open this help again any time with the \u201e?\u201c button."),
             None, None),
        ]
    if zweig == "help:doctrines":
        return [
            (None,
             t("Doctrines"),
             t("A doctrine is a set of ship fits. This page shows how well your hub is stocked with them."),
             None, None),
            (("ms_hub", "ms_fetch_btn"),
             t("Trade hub"),
             t("Where your doctrines are sold and stock is measured. \u201eFetch market\u201c loads its orders."),
             None, None),
            ("_ms_regel_card",
             t("Rules"),
             t("What counts as buyable (up to Jita price plus this margin) and how many complete ships mean 100 %."),
             None, None),
            ("ms_neu_btn",
             t("Create new doctrine"),
             t("Create a doctrine first, then add its ships inside it with \u201eAdd ship\u201c."),
             None, None),
            ("ms_scroll",
             t("The doctrine cards"),
             t("Fill the hub: \u201eSelect\u201c, then \u201eBuildplan/Shopping\u201c. Finished ships for contracts: \u201eBuild complete ships\u201c."),
             None, None),
            ("ms_docs",
             t("Overview"),
             t("One row per doctrine: stock %, build cost and profit for one complete set."),
             None, None),
            (None,
             t("That is this page"),
             t("Open this help again any time with the \u201e?\u201c button."),
             None, None),
        ]
    if zweig == "help:portfolio":
        return [
            (None,
             t("Portfolio"),
             t("Everything you hold for trading: what you paid, what it sells for at your hub and what to do with it."),
             None, None),
            ("pf_listen_btn",
             t("Items from"),
             t("List everything, only trade items, or only what one of your build plans built."),
             None, None),
            ("refresh_btn",
             t("Refresh"),
             t("\u201eRefresh\u201c loads your data from EVE again. MoMa also does it by itself when the data is older than 30 minutes."),
             None, None),
            (("k_wealth_c", "k_wallet_c", "k_invested_c", "k_value_c", "k_pl_c", "k_flag_c"),
             t("Cockpit"),
             t("The ring shows where your ISK is. Drag to turn the rings, or click a small one: profit since your last start, 7 and 30 days, P/L."),
             None, None),
            ("pf_table",
             t("The list"),
             t("\u201eStatus\u201c says what to do: sell, hold, no purchase price, or build material. The reason is in the cell's tooltip."),
             None, None),
            (("pf_nur_hub", "pf_markt_zeigen"),
             t("Two switches"),
             t("\u201eOnly at hub\u201c: only what is at the hub chosen at the top. \u201eShow items in market\u201c: also what stands in your sell orders."),
             None, None),
            ("opt:cont_box",
             t("Containers"),
             t("Containers you exclude here do not count towards stock, signals or profit."),
             None, None),
            (None,
             t("That is this page"),
             t("Open this help again any time with the \u201e?\u201c button."),
             None, None),
        ]
    # (emm1489, Nutzer 18.12.2026 am Bild der rechten Leiste: "hier auch
    # ein '?' Symbol dass alle Tabs in der rechten Sidebar kurz erklaert.
    # Dasselbe fuer die linke sidebar.") Je Eintrag EIN Satz; die Tour
    # wechselt KEINE Seite ("rail:<n>" bzw. "nav:<x>" ohne Tab-Schluessel).
    # Wo eine Seite ihre eigene Tour hat, steht hier deren erster Satz -
    # EIN Text je Seite, keine zweite Beschreibung.
    # (emm1493) DER GLOBALE HUB - "?" links neben der Hub-Auswahl.
    if zweig == "help:hub":
        return [
            (None, t("The global hub"),
             t("The market Eve MoMa works with. Prices, margins and deals on almost every page come from this one place."),
             None, None),
            ("g_hub", t("Where it applies"),
             t('Daytrade, Swing, Portfolio, Sell list, Order update, Shopping list and Industry use it. Regional Trading, Firesales and Doctrines have their own.'),
             None, None),
            ("g_scan_btn", t("After switching"),
             t("Run \u201eMarket scan\u201c again after you switch \u2013 until then the pages still show the prices of the old hub."),
             None, None),
            ("g_struct_btn", t("Add a hub"),
             t("The \u201e+\u201c adds a player structure or any NPC station: dock there, right-click its name, \u201eCopy Info\u201c, paste it here."),
             None, None),
            ("g_struct_btn", t("What a structure needs"),
             t("A linked character with docking and market access there. Link characters under \u201eCharacters\u201c."),
             None, None),
            ("g_hub", t("Remove a hub"),
             t("Select it, right-click the hub box and choose \u201eRemove \u2026 from the list\u201c. The five big NPC hubs cannot be removed."),
             None, None),
            (None, t("That is the hub"),
             t("Open this help again any time with the \u201e?\u201c button."),
             None, None),
        ]
    if zweig in ("help:rail", "help:sidebar"):
        def _satz(seite):
            return schritte("help:" + seite)[0][2]
        _ende = (None, t("That is this bar"),
                 t("Open this help again any time with the \u201e?\u201c button."),
                 None, None)
        if zweig == "help:rail":
            return [
                (None, t("The industry bar"),
                 t("Everything for building. One sentence per entry \u2013 this help does not switch pages."),
                 None, None),
                ("rail:0", t("Scanner"), _satz("scanner"), None, None),
                ("rail:1", t("My blueprints"), _satz("blueprints"), None, None),
                ("rail:5", t("Build from stock"), _satz("bfs"), None, None),
                ("rail:new", t("New build plan"),
                 t("Starts a build plan for an item you choose \u2013 search it by name."),
                 None, None),
                ("rail:2", t("My build plans"),
                 t("Your saved build plans with progress and profit. Open one to go on building."),
                 None, None),
                ("rail:8", t("Doctrines"), _satz("doctrines"), None, None),
                ("rail:4", t("Industry jobs"), _satz("jobs"), None, None),
                ("rail:7", t("Assets"),
                 t("What your characters own and where it lies."), None, None),
                ("rail:6", t("Stock locations"), _satz("stock"), None, None),
                ("rail:3", t("Structures"), _satz("structures"), None, None),
                _ende]
        return [
            (None, t("The tools bar"),
             t("Trading and account pages. One sentence per entry \u2013 this help does not switch pages."),
             None, None),
            ("nav:portfolio", t("Portfolio"), _satz("portfolio"), None, None),
            ("nav:profit", t("Profits"), _satz("profit"), None, None),
            ("nav:shopping", t("Shopping list"), _satz("shopping"), None, None),
            ("nav:sell", t("Sell list"), _satz("sell"), None, None),
            ("nav:orders", t("Order update"), _satz("orders"), None, None),
            ("nav:transactions", t("Transactions"),
             t("Every buy and sell EVE reports. This is where profit comes "
               "from."), None, None),
            ("nav:market", t("Price history"),
             t("The price of a single item over time - useful before you "
               "commit to a big buy."), None, None),
            ("nav:mstats", t("Market stats"),
             t("Your regions ranked by ISK traded in 90 days, with the top items of each place."),
             None, None),
            ("nav:characters", t("Characters"),
             t("Link your characters here - wallet, assets and orders come from them. A player structure becomes a hub with the \u201e+\u201c button next to the hub at the top."),
             None, None),
            ("nav:settings", t("Settings"),
             t("Sales tax, broker fees, colour theme and interface size. Worth a look once."),
             None, None),
            _ende]
    if zweig == "help:profit":
        return [
            (None,
             t("Profits"),
             t("Your real profit from finished sales: what you sold, minus what it cost, sales tax and broker fees."),
             None, None),
            ("pr_listen_btn",
             t("Profit from"),
             t("Count all sales, only trades, or only what one or more of your build plans built."),
             None, None),
            ("pr_window",
             t("Period"),
             t("How far back sales count. \u201eAll\u201c is the safest: a short period can cut off the purchases that belong to a sale."),
             None, None),
            ("opt:pr_handels_btn",
             t("Trading characters"),
             t("Tick who trades. Only their sales count here. What the others buy is own use and does not lower your profit."),
             None, None),
            (("pk_net_c", "pk_margin_c", "pk_rev_c", "pk_trades_c"),
             t("Cockpit"),
             t("The ring shows where your revenue went. Drag to turn the rings, or click a small one: profit since your last start, 7 and 30 days."),
             None, None),
            ("pr_table",
             t("The list"),
             t("One row per item: its cost, your average sale price and the profit. Hammer = built. Right-click shows the single buys and sales."),
             None, None),
            ("pr_table",
             t("What counts"),
             t("A sale only counts when MoMa knows what the item cost: a market buy or a build plan. Items from contracts, PI or loot are left out."),
             None, None),
            (None,
             t("That is this page"),
             t("Open this help again any time with the \u201e?\u201c button."),
             None, None),
        ]
    if zweig == "help:shopping":
        return [
            (None,
             t("Shopping list"),
             t("Everything you want to buy: from Daytrade, Swing, build plans or added by hand."),
             None, None),
            (("sh_listen_btn", "sh_plan_art"),
             t("Shopping for"),
             t("Choose your standard trading list or one frozen build plan. You always see one list. The switch sets buy orders or sell orders."),
             None, None),
            # (emm1878) seit Preise von Haus aus nur auf Knopfdruck kommen
            (("_sh_preise_btn", "_sh_load_btn"),
             t("Load prices"),
             t("Fetches the current prices. It blinks when prices are missing or older than 5 minutes. Settings can load them for you."),
             None, None),
            (("sh_name", "sh_qty"),
             t("Add an item"),
             t("Type any item name and a quantity, then \u201eAdd\u201c."),
             None, None),
            ("_sh_copy_btn",
             t("Copy multibuy"),
             # (emm1404) nach der KAUFART der Zeile, nicht mehr nach ihrer
             # Herkunft - auch Plan-Zeilen koennen auf "Buy order" stehen.
             t("Copies the rows set to instant purchase for EVE's Multibuy. If none is left, it copies the build plan rows set to \u201eBuy order\u201c instead."),
             None, None),
            (("_sh_step_toggle", "_sh_next_btn"),
             t("Work-through mode"),
             t("\u201eNext\u201c opens every open item in game one after the other and copies the buy order price. You place the order."),
             None, None),
            # (emm1404, Nutzer 13.12.2026: "in der shopping list erwaehne auch
            # hier im tooltipp das man den Next button per rechtsklick auf
            # einen shortcut legen kann") - derselbe Schritt wie in "Order
            # update"; die Taste ist dieselbe (`_ord_next_taste_menue`).
            (("_sh_step_toggle", "_sh_next_btn"),
             t("A key for \u201eNext\u201c"),
             t("Right-click \u201eNext\u201c \u2192 \u201eAssign a key \u2026\u201c. The key then presses \u201eNext\u201c even while MoMa is in the background, e.g. from inside the game."),
             None, None),
            # (emm1678) der Kasten statt des Tools-Menues
            ("_sh_kasten",
             t("How much to buy"),
             t("Set share and days, e.g. 25 % of what sells in 5 days. \u201eSuggested quantity\u201c fills that in for every item of your trading list."),
             None, None),
            ("sh_table",
             t("The list"),
             t("Select an item: \u201eHow much to buy\u201c on the right shows a buy order suggestion for it."),
             None, None),
            # (emm1680)
            ("_sh_fav_seite",
             t("Favourites"),
             t("Your lasting list with the same buttons. Right-click any item in MoMa \u2192 \u201eAdd to favourites\u201c. What you buy is not taken off here."),
             None, None),
            (None,
             t("That is this page"),
             t("Open this help again any time with the \u201e?\u201c button."),
             None, None),
        ]
    if zweig == "help:sell":
        return [
            (None,
             t("Sell list"),
             t("What you want to sell, with a sale price for each item. It fills from the portfolio: everything marked SELL there."),
             None, None),
            ("sl_listen_btn",
             t("Selling for"),
             t("Tick your trading list and/or build plans. A plan lists its end products with build cost, hub price, profit and the price for your target margin."),
             None, None),
            # (emm1878) seit Preise von Haus aus nur auf Knopfdruck kommen
            (("_sl_preise_btn", "_sl_load_btn"),
             t("Load prices"),
             t("Fetches the current prices. It blinks when prices are missing or older than 5 minutes. Settings can load them for you."),
             None, None),
            # (emm1394) WANN "SELL"? (Discord, Spaceballs 2: "Add that bit of
            # info to the '?' so people understand what the criteria for
            # filling the sell list is"; Nutzer 13.12.2026: "Erwaehne ... das
            # mit der Zielmarge und wo sie einstellbar ist in settings - mache
            # settings im Namen als button zum draufklicken der Button fuehrt
            # einem dahin und laesst es blinken"). Der Verweis
            # "settings:<Feld>" wird in `TutorialFenster._link` aufgeloest.
            (None,
             t("When does an item get SELL?"),
             t("When its net margin (after tax and broker) reaches your target margin. Set it in <a href=\"settings:s_margin\">Settings</a> \u2013 click the word."),
             None, None),
            ("_sell_target_btn",
             t("All at target price"),
             t("On: the price that earns your target margin \u2013 or the market price when that is higher. Off: one tick under the best sell."),
             None, None),
            ("_sell_copy_btn",
             t("Copy prices to the game"),
             t("Copies all prices. In EVE's sell window choose \u201eImport prices from clipboard (Decimal Point)\u201c \u2013 all are set at once."),
             None, None),
            (("_sl_fill_btn", "_sl_hide_act"),
             t("Fill from portfolio"),
             t("\u201eFill from portfolio\u201c rebuilds the list. \u201eHide active orders\u201c hides items this character is still buying."),
             None, None),
            ("_sell_paste_btn",
             t("Sell straight from the hangar"),
             t("Paste a hangar selection (Ctrl+C in the inventory), then \u201eCopy undercut sell\u201c: one tick under the best sell at the active hub."),
             None, None),
            ("sell_table",
             t("The list"),
             t("Click a sale price in the list to copy just that one."),
             None, None),
            (None,
             t("That is this page"),
             t("Open this help again any time with the \u201e?\u201c button."),
             None, None),
        ]
    if zweig == "help:orders":
        return [
            (None,
             t("Order update"),
             t("Shows which of your open orders were outbid or undercut and helps you reprice them quickly."),
             None, None),
            ("ord_listen_btn",
             t("Orders for"),
             t("Starts with your trade orders only. Tick build plans to see their orders too \u2013 the cockpit says how many are hidden."),
             None, None),
            ("_ord_load_btn",
             t("Check orders"),
             t("Fetches your open orders and the market prices and marks where you were outbid or undercut. EVE caches orders up to ~20 min."),
             None, None),
            # (emm1404, Nutzer 13.12.2026, Bild des Schritts "Two lists": "es
            # sind jetzt 3 Tabs").
            ("_orders_inner",
             t("Three lists"),
             t("Buy orders (outbid?), sell orders (undercut?) and orders running out \u2013 one tab each."),
             None, None),
            ("_ord_ablauf_karte",
             t("Orders running out"),
             t("The third tab: your open orders whose time on the market ends soon, with the new price and whether adjusting is worth it."),
             None, None),
            (("_ord_step_toggle", "_ord_next_btn"),
             t("Work-through mode"),
             t("Switch it on and \u201eNext\u201c appears: it opens every order that needs repricing in game and copies the new price. You paste it."),
             None, None),
            (("_ord_step_toggle", "_ord_next_btn"),
             t("A key for \u201eNext\u201c"),
             t("Right-click \u201eNext\u201c \u2192 \u201eAssign a key \u2026\u201c. The key then presses \u201eNext\u201c even while MoMa is in the background, e.g. from inside the game."),
             None, None),
            (("_ord_step_toggle", "_ord_next_btn"),
             t("Careful with that key"),
             t("While MoMa is running, the key belongs to MoMa alone \u2013 no other program reacts to it. Pick one you need nowhere else."),
             None, None),
            (("_ord_step_toggle", "_ord_int_cb"),
             t("Skip if updated within"),
             t("On: \u201eNext\u201c skips orders you repriced less than this long ago. Off: every flagged order is offered again."),
             None, None),
            ("_ord_erl_spin",
             t("Done orders"),
             t("Filled, expired and cancelled orders stay at the bottom of the list for this many days. 0 = off."),
             None, None),
            (None,
             t("That is this page"),
             t("Open this help again any time with the \u201e?\u201c button."),
             None, None),
        ]
    if zweig == "help:scanner":
        return [
            (None,
             t("Scanner"),
             t("Finds what is worth building: build cost against sale price for the blueprints that match your filters."),
             None, None),
            (("g_scan_btn", "g_sde_btn"),
             t("First: prices and recipes"),
             t("The scanner needs a market scan of your hub and the recipes \u2013 both buttons are at the top."),
             None, None),
            (("b_preset", "b_cap_mode"),
             t("Preset"),
             t("Pick a preset \u2013 it sets the fine filters. \u201eCapital mode\u201c shows only capital ships."),
             None, None),
            ("b_filter_card",
             t("Fine filters"),
             t("Tech level, category, race, minimum margin and volume. Open them only to tune a preset."),
             None, None),
            ("b_compute_btn",
             t("Find blueprints"),
             t("Calculates the list from the scanned prices and the recipes."),
             None, None),
            ("b_table",
             t("The list"),
             t("Right-click an item \u2192 \u201eOpen build plan\u201c. A double-click opens its price history."),
             None, None),
            (None,
             t("That is this page"),
             t("Open this help again any time with the \u201e?\u201c button."),
             None, None),
        ]
    if zweig == "help:bfs":
        return [
            (None,
             t("Build from stock"),
             t("How many runs of your own blueprints the material in your hangar allows \u2013 with the same stock rules as the build plan."),
             None, None),
            ("_bfs_refresh_btn",
             t("Refresh"),
             t("Reads blueprints and stock again. Material reserved by locked build plans does not count."),
             None, None),
            (("_bfs_nur_cb", "_bfs_cb_end", "_bfs_cb_comp", "_bfs_cb_react", "_bfs_cb_profit"),
             t("Filters"),
             t("\u201eOnly buildable\u201c hides what your stock cannot build. The rest narrows to end products, components, reactions or profitable items."),
             None, None),
            ("_bfs_table",
             t("The list"),
             t("\u201eRuns\u201c = how often you can build it now. \u201eLimited by\u201c = the material that stops the next run. Right-click \u2192 \u201eOpen build plan\u201c."),
             None, None),
            (None,
             t("That is this page"),
             t("Open this help again any time with the \u201e?\u201c button."),
             None, None),
        ]
    if zweig == "help:firesales":
        return [
            (None,
             t("Firesales"),
             t("Finds public contracts that sell items below their market value."),
             None, None),
            (("fs_hub", "fs_wert"),
             t("Where and at which value"),
             t("The contracts of this place's region are searched. Value at: the sell price (you list an order) or the buy price (sell instantly)."),
             None, None),
            ("fs_rigs",
             t("Fitted rigs"),
             t("On: rigs in a ship contract count as fitted and their value is deducted \u2013 rigs are destroyed on removal."),
             None, None),
            ("fs_go",
             t("Scan contracts"),
             t("Values every contract at the prices of your last market scan. BPCs and items without a price count as 0."),
             None, None),
            (("fs_min_preis", "fs_max_n", "fs_min_rabatt"),
             t("Limits"),
             t("Minimum price, how many contracts to check (newest first) and the minimum discount."),
             None, None),
            ("_beste_karte_fs",
             t("Best deals"),
             t("Only deals with a good rating, tradability, volume and margin. A click takes you to the deal and selects it."),
             None, None),
            ("fs_table",
             t("The list"),
             t("Profit and discount against the market value. Right-click a deal to open it in game."),
             None, None),
            (None,
             t("That is this page"),
             t("Open this help again any time with the \u201e?\u201c button."),
             None, None),
        ]
    if zweig == "help:plans":
        return [
            (None, t("My build plans"),
             t("Your saved build plans. This help explains the buttons of this page."),
             None, None),
            ("plan:rank", t("The number is the priority"),
             t("Plan #1 gets stock and reserved material first; the plans behind it buy the rest."),
             None, None),
            ("bp_order_btn", t("Arrange plans yourself"),
             t("Switch it on and drag the cards into your order. That order is the priority."),
             None, None),
            ("bp_progress_btn", t("Sort by progress"),
             t("Display only: frozen plans first by progress, plans in the making below, finished ones last. The priority stays your own order."),
             None, None),
            ("plan:bar", t("Progress bar"),
             t("Built units of planned units, read from your EVE jobs when the page opens. \u201e(shared)\u201c: another plan builds the same end product."),
             None, None),
            ("plan:lock", t("The lock: reserved material"),
             t("Reserves the material of this plan, so other plans buy their own. Amber means reserved."),
             None, None),
            ("plan:card", t("Frozen plans"),
             t("Freeze a plan in the build plan window before buying: prices and quantities stay as they are that day."),
             None, None),
            ("plan:sell", t("Sell list"),
             t("Flies the end products you really built to the sell list. Works after \u201eDone\u201c."),
             None, None),
            ("bp_merge_btn", t("Merge build plans"),
             t("Tick several plans and they become one. The round arrow on the merged card splits them again."),
             None, None),
            ("bp_archiv_btn", t("Archive"),
             t("Opens the archive. A completed plan gets there with the button on its card; nothing is deleted."),
             None, None),
            ("_plan_seitenpanel", t("Profit overview"),
             t("Profit per plan after fees. Untick a plan to leave it out of the total."),
             None, None),
            (None, t("That is this page"),
             t("Open this help again any time with the \u201e?\u201c button."),
             None, None),
        ]
    if zweig == "trading":
        return [
            # IN DER REIHENFOLGE DES HANDELS (emm1491, Nutzer 18.12.2026:
            # "ueberdenke die Reihenfolge des Tutorial und dann mache es so
            # wie es sein soll deiner Meinung nach"). Vorher kamen nach Hub
            # und Market scan NEUN Seiten der linken Leiste (alle noch leer),
            # erst dann der erste Deal, und die Gebuehren (Settings) an
            # 12. Stelle. Jetzt: EINRICHTEN (Charakter, Gebuehren, Hub,
            # Preise) -> FINDEN (Daytrade, Swing, Regional) -> KAUFEN
            # (Shopping list) -> HALTEN (Portfolio) -> VERKAUFEN (Sell list,
            # Order update) -> ERGEBNIS (Transactions, Profits) ->
            # NACHSCHLAGEN (Price history, Market stats - neu in der Tour).
            # (emm1784, Nutzer 28.12.2026: "ob dieses noch zum redesign von
            # MoMa passt ... kurz und einfach"): neu die Karte mit den besten
            # Deals und die Handels-Charaktere; Einkaufsliste, Verkaufsliste
            # und Order update nennen ihren wichtigsten Knopf.
            (None, t("Welcome to EVE-MoMa"),
             t("This tour shows you the trading side in a few short steps. "
               "You can keep clicking in the tool while it runs."), None, None),
            ("nav:characters", t("Characters"),
             t("Link your characters here - wallet, assets and orders come from them. A player structure becomes a hub with the \u201e+\u201c button next to the hub at the top."),
             "characters", None),
            ("nav:settings", t("Settings"),
             t("Sales tax, broker fees, colour theme and interface size. Worth a look once."), "settings", None),
            ("g_hub", t("Your hub"),
             t("Everything is calculated for this market. Pick the station "
               "you trade at - your own structures can be added later."),
             None, None),
            ("g_scan_btn", t("Market scan"),
             t("This fetches the prices. Without it the deal lists stay "
               "empty."), None, None),
            ("nav:deals", t("Daytrade"),
             t("Buy and sell at the SAME station: you profit from the gap "
               "between buy and sell orders."), "deals", None),
            (("d_mode", "d_preset"), t("Strategy and presets"),
             t("The two dropdowns decide WHAT is searched for. Start with a "
               "preset - it sets all the filters for you."),
             "deals", None),
            (("deals_btn", "g_hub"), t("Load deals"),
             t("Nothing loads without a hub: the list is built for the hub "
               "selected at the top."), "deals", None),
            (("_beste_karte_day", "_wagen_karte_day"),
             t("Buy a good deal"),
             t("The best deals stand on the right. Right-click an item in the list to put it into the shopping list."),
             "deals", None),
            ("nav:swing", t("Swing Trade"),
             t("Buy low now, sell later when the price returns to normal. "
               "Needs patience, not a second station."), "swing", None),
            (("h_mode", "h_preset"), t("Strategy and presets"),
             t("Same idea as in Daytrade: the preset sets the filters. Here "
               "they look for prices that dropped below their usual level."),
             "swing", None),
            (("hold_btn", "g_hub"), t("Load deals"),
             t("Same here: without a hub selected at the top nothing is "
               "loaded."), "swing", None),
            ("nav:region", t("Regional Trading"),
             t("Buy in one region, sell in another. You can enter your own "
               "freight cost per m\u00b3 - the profit is calculated after it."),
             "region", None),
            (("rg_src", "rg_tgt"), t("Two hubs instead of one"),
             t("Different from the other two: here you pick where you BUY and "
               "where you SELL. The hub at the top is not used."),
             "region", None),
            (("rg_buyer", "rg_seller"), t("Who buys, who sells"),
             t("The character who buys and the one who sells - their skills "
               "set the fees. The same character twice is fine."),
             "region", None),
            ("rg_preset", t("Strategy"),
             t("The strategy sets the filters - for example freight-efficient, "
               "which prefers profit per cubic metre."), "region", None),
            (("rg_go", "rg_src", "rg_tgt", "rg_buyer", "rg_seller"),
             t("Load deals"),
             t("Nothing loads until BOTH hubs are picked. The hub at the top "
               "does not matter here."), "region", None),
            ("nav:shopping", t("Shopping list"),
             t("Everything you want to buy. \u201eSuggested quantity\u201c fills in how much, \u201eCopy multibuy\u201c copies the list for the game."),
             "shopping", None),
            ("nav:portfolio", t("Portfolio"),
             t("Shows you when to sell an item and when to hold it a "
               "little longer until the margin is right \u2013 you read "
               "that off the \u201eStatus\u201c column."),
             "portfolio", None),
            ("nav:sell", t("Sell list"),
             t("\u201eFill from portfolio\u201c brings in everything marked SELL there, with a sale price for each item."),
             "sell", None),
            ("nav:orders", t("Order update"),
             t("\u201eCheck orders\u201c shows which of your orders were undercut or outbid, and the new price for each."),
             "orders", None),
            ("nav:transactions", t("Transactions"),
             t("Every buy and sell EVE reports. This is where profit comes "
               "from."), "transactions", None),
            ("nav:profit", t("Profits"),
             t("Real profit per item after your sales tax and broker fees."),
             "profit", None),
            ("opt:pr_handels_btn",
             t("Trading characters"),
             t("Tick who trades. Only their sales count here. What the others buy is own use and does not lower your profit."),
             "profit", None),
            ("nav:market", t("Price history"),
             t("The price of a single item over time - useful before you "
               "commit to a big buy."), "market", None),
            ("nav:mstats", t("Market stats"),
             t("Your regions ranked by ISK traded in 90 days, with the top items of each place."),
             "mstats", None),
            # KEIN BLINKEN AM SCHLUSS (Nutzer, Sitzung 17): es gibt nichts
            # mehr zu klicken - ein blinkender Knopf fordert nur dazu auf.
            (None, t("That is the trading side"),
             t("You can start this tour again any time with the button on the "
               "bottom left."), "portfolio", None),
        ]
    return [
        (None, t("Welcome to EVE-MoMa"),
         t("This tour shows you the industry side. You can set things up as "
           "you go."), None, None),
        ("nav:build", t("The Industry tab"),
         t("Everything about building lives here. The panel on the right is "
           "your starting point."), "build", None),
        (("bau:3", "_struct_add_btn", "_struct_link_btn"),
         t("Structures first"),
         t("Add the places you build in, with their rigs. Only then material, time and job cost are right."), "build", None),
        (("bau:0", "b_compute_btn"), t("Scanner"),
         t("Finds what is worth building right now. Right-click an item \u2192 \u201eOpen build plan\u201c."),
         "build", None),
        (("bau:1", "bp_refresh_btn", "g_sde_btn"), t("My blueprints"),
         t("\u201eLoad blueprints\u201c fetches YOUR blueprints from EVE. \u201eLoad SDE\u201c at the top loads the recipes for everything."), "build", None),
        ("_bau_newplan_btn", t("Create a build plan"),
         t("Right-click a blueprint in the scanner or in My blueprints, or click \u201eNew build plan\u201c here."), "build", None),
        (("_bau_newplan_btn", "_picker_open_btn"), t("Open a build plan now"),
         t("Click the highlighted button and type an item, for example "
           "\u201eRetribution\u201c - the next steps then explain the tabs on "
           "YOUR plan."), "build", "bauplan_offen"),
        # (emm1784, Nutzer 28.12.2026) DIE CHECKLISTE ZUERST - sie fuehrt
        # durch den Bauplan; danach je Tab EIN Schritt, in ihrer Reihenfolge
        # (einfrieren und einkaufen vor dem Runplaner), dieselben Texte wie
        # hinter dem "?" des Bauplans.
        (("bd:tab:" + t("Recipe structure"), "_bd_cl_karte"),
         t("Follow the checklist"),
         t("It guides you tab by tab to the end of the build plan. Amber points are open: click one and MoMa shows you where to set it."),
         None, None),
        (("bd:tab:" + t("Recipe structure"), "_bd_cl_karte"),
         t("Make every point green"),
         t("\u201eKeep it\u201c accepts what is already set. When all points are green, \u201eNext\u201c takes you to the next tab."),
         None, None),
        (("bd:tab:" + t("Recipe structure"), "_bd_auto_plan_cb"),
         t("Auto build plan"),
         t("The shortcut: it sets up the whole plan in one go. You still save, freeze and buy yourself."),
         None, None),
        ("bd:tab:" + t("Recipe structure"), t("Recipe structure"),
         t("The full tree from the finished item down to ore. The column \u201eAction\u201c says whether you build or buy it."), None, None),
        # DER REITER GEHOERT ZUM SCHRITT (Nutzer-Befund 16.09.2026): "gehe ich
        # Back einen Schritt zurueck, haengt es im Invention-Tab fest". Die
        # Karte "Build or buy?" steht neben der REZEPTSTRUKTUR, schaltete den
        # Reiter aber nicht - wer von Schritt 10 (Invention) zurueckging,
        # blieb dort. Ein Schritt muss seinen Zustand selbst herstellen,
        # sonst haengt er davon ab, WOHER man kommt. Dieselbe Schreibweise
        # wie bei "Materials" weiter unten: Reiter zuerst, dann das Element.
        # BEIDE KARTEN BLINKEN (Nutzer 18.09.2026): der Text spricht von
        # "Production depth", geblinkt hat nur "Build or buy?".
        (("bd:tab:" + t("Recipe structure"), "_bd_karte_bauenkaufen",
          "_bd_karte_tiefe"),
         t("Build or buy?"),
         t("Decides what you make yourself. 'Production depth' switches whole "
           "stages at once."), None, None),
        ("bd:tab:" + t("Invention"),
         t("Invention"),
         t("Only for T2. Pick a decryptor in \u201eAuto-Decryptor\u201c \u2013 it also shares the invention jobs out over your characters."),
         None, None),
        ("bd:tab:" + t("Blueprints"),
         t("Blueprints"),
         t("Which blueprints the plan uses and which are missing. \u201eBuy Missing Blueprints\u201c copies the ones you lack."),
         None, None),
        ("bd:tab:" + t("Materials"),
         t("Materials"),
         t("Every material of the plan: what you own, what is missing and what you build yourself."),
         None, None),
        (("_bd_save_btn", "_bd_frozen_btn"),
         t("Save and freeze"),
         t("Freeze before you buy: prices and quantities stay fixed. A frozen plan cannot be changed until you unfreeze it."),
         None, None),
        (("bd:tab:" + t("Materials"), "_bd_mat_copy_btn"),
         t("Create a shopping list"),
         t("Click \u201eCreate shopping list\u201c, then \u201eCopy for Multibuy (sell orders)\u201c and paste it into the Multibuy window in EVE."),
         None, None),
        ("bd:tab:" + t("Run planner"),
         t("Run planner"),
         t("Start the jobs from top to bottom. Click a name or a runs button: it is copied and you paste it in EVE."),
         None, None),
        # ZURUECK IM HAUPTFENSTER: der Bauplan geht dafuer zu (s. `zeigen`).
        ("bau:2",
         t("My build plans"),
         t("Your saved plans. When everything is delivered, click \u201eDone\u201c and then \u201eSell list\u201c on the card."),
         "build", None),
        ("bau:4",
         t("Industry jobs"),
         t("All running jobs of all your characters, and which slots are free."),
         "build", None),
        ("bau:6",
         t("Stock locations"),
         t("Where the material of your build plans is lying: character, hangar and container."),
         "build", None),
        (None, t("That is the industry side"),
         t("You can start this tour again any time with the button on the "
           "bottom left."), "portfolio", None),
    ]


class TourKarte(HoloKarte):
    """Der Grund des Tour-Fensters: wie jede Karte, nur golden und deutlich
    dunkler als das Werkzeug dahinter (Nutzer, Sitzung 17: "es laesst sich
    kaum unterscheiden") - #03060B liegt klar unter BG (emm1851)."""

    DUNKEL = theme.TOUR_GRUND
    _titel = None

    def __init__(self):
        super().__init__(amber=True)

    def unter(self, titel):
        """Unter `titel` liegt der Strich der Kartentitel."""
        self._titel = titel

    def _malen(self):
        d = self.devicePixelRatioF()
        pm = QPixmap(self.size() * d)
        pm.setDevicePixelRatio(d)
        pm.fill(QColor(self.DUNKEL))
        w, h = self.width(), self.height()
        gold = QColor(theme.AMBER)
        p = QPainter(pm)
        if not cockpit.KLASSISCH:
            g = QLinearGradient(0, 0, 0, 60)
            gold.setAlpha(44)
            g.setColorAt(0, gold)
            gold.setAlpha(0)
            g.setColorAt(1, gold)
            p.fillRect(QRectF(0, 0, w, 60), g)
            cockpit.waben_malen(p, self)
        gold.setAlpha(255)
        p.setPen(QPen(gold, 2))
        p.drawRect(QRectF(1, 1, w - 2, h - 2))
        p.end()
        self._grund = (self._stand(), pm)

    def paintEvent(self, ev):
        super().paintEvent(ev)
        if self._titel is None or cockpit.KLASSISCH:
            return
        y = self._titel.geometry().bottom() + 4
        g = QLinearGradient(16, 0, self.width() - 16, 0)
        gold = QColor(theme.AMBER)
        gold.setAlpha(150)
        g.setColorAt(0, gold)
        gold.setAlpha(0)
        g.setColorAt(1, gold)
        p = QPainter(self)
        p.fillRect(QRectF(16, y, self.width() - 32, 1.4), g)
        p.end()


class TutorialFenster(QFrame):
    """Das kleine Fenster selbst. Kennt das Hauptfenster, damit es Reiter
    umschalten und Elemente hervorheben kann."""

    def __init__(self, mw, zweig):
        super().__init__(mw)
        self.mw = mw
        self.zweig = zweig
        self.i = 0
        self.ist_hilfe = str(zweig).startswith("help:")      # emm1358
        self.schritte = schritte(zweig)
        # (emm1365) HILFE-TOUR: EIN SCHRITT, DESSEN ELEMENT ES GAR NICHT
        # GIBT, FAELLT WEG - z. B. die Karte "Which structure for which
        # activity?" ohne eigene Struktur, oder "Sell list" auf einer
        # Plan-Karte ohne diesen Knopf. Einmal beim Start, damit die
        # Zaehlung "3 / 5" stimmt. Die grosse Tour bleibt unveraendert.
        if self.ist_hilfe:
            self.schritte = [_st for _st in self.schritte
                             if not self._schritt_fehlt(_st)]
        self._hervor = []
        self._rahmen = []
        # BLINKEN (Nutzer, Sitzung 17: "lass alle Knoepfe die man im Tutorial
        # druecken soll blinken damit man sie erkennt"). Ein Zeitgeber
        # wechselt den Rahmen - kein Dauerleuchten, das man uebersieht.
        self._blink_an = False
        self._blink = QTimer(self)
        self._blink.setInterval(600)
        self._blink.timeout.connect(self._blinken)
        # WARTEN AUF EINE AKTION: solange die Bedingung nicht erfuellt ist,
        # bleibt "Weiter" gesperrt. Alle 400 ms nachsehen - der Nutzer soll
        # nichts extra druecken muessen, damit es weitergeht.
        # LAUFEND NACHFUEHREN: Fenster verschieben, Groesse aendern, Bauplan
        # aufziehen - alles ohne Ereignis, das man sauber abfangen koennte.
        # Ein Zeitgeber ist hier ehrlicher als ein Dutzend Ereignisfilter.
        self._folgen = QTimer(self)
        self._folgen.setInterval(200)
        self._folgen.timeout.connect(self._nachfuehren)
        self._folgen.start()
        self._warte = QTimer(self)
        self._warte.setInterval(400)
        self._warte.timeout.connect(self._warte_pruefen)

        # EIGENES FENSTER, DAS OBEN BLEIBT (Nutzer-Fund Sitzung 17: "der
        # Bauplan rutscht in den Hintergrund" / "wenn man das Haupttool
        # herumzieht, verschiebt sich das Tutorial-Fenster nicht mit").
        # Als KIND des Hauptfensters lag es zwangslaeufig hinter jedem
        # eigenen Fenster (Bauplan) und klebte an festen Koordinaten.
        # NUR UEBER DEM EIGENEN FENSTER, nicht ueber allen Programmen
        # (Nutzer, Sitzung 17: "das Tutorial-Fenster ist jetzt generell ueber
        # allen Programmen ganz vorne"). Ein Qt.Tool-Fenster liegt IMMER ueber
        # seinem Besitzer - und den haengen wir passend um. Ein
        # WindowStaysOnTopHint waere darueber hinaus vor Discord & Co. und
        # damit zu aufdringlich.
        self.setWindowFlags(Qt.Tool | Qt.FramelessWindowHint)
        self.setObjectName("TutorFrame")
        # DEUTLICH DUNKLER ALS DAS WERKZEUG UND GOLDENER RAHMEN (Nutzer,
        # Sitzung 17: "es laesst sich kaum unterscheiden ... die Umrandung in
        # unserer Icon-Goldfarbe faende ich schoener"). #03060B liegt klar
        # unter BG (#080D16); das Gold stammt aus dem Programmsymbol.
        # SEIT 29.12.2026 (emm1851) IM RAHMEN VON EVE MOMA - Winkel, Waben,
        # Titelstreifen, dieselben Knoepfe (Nutzer: "Das Tutorial hat auch
        # einaltes Design, mach dieses auch nach neuem moma design"). Dunkler
        # als das Werkzeug und golden bleibt es (`TourKarte`).
        self.setFixedWidth(400)
        _aussen = QVBoxLayout(self)
        _aussen.setContentsMargins(0, 0, 0, 0)
        self.karte = TourKarte()
        _aussen.addWidget(self.karte)
        v = self.karte.inhalt
        v.setContentsMargins(16, 12, 16, 14)
        v.setSpacing(9)
        _kopf = QHBoxLayout()
        _kopf.setSpacing(10)
        self.titel = QLabel("")
        self.titel.setWordWrap(True)
        self.titel.setStyleSheet(
            f"color:{theme.AMBER}; font-size:19px; font-weight:800; "
            f"letter-spacing:1px; background:transparent;")
        _kopf.addWidget(self.titel, 1)
        v.addLayout(_kopf)
        self.karte.unter(self.titel)
        self.text = QLabel("")
        self.text.setWordWrap(True)
        self.text.setStyleSheet(
            f"color:{theme.TEXT}; font-size:15px; background:transparent;")
        # (emm1394) EIN WORT IM TEXT KANN EIN KNOPF SEIN: `<a
        # href="settings:<Feld>">` springt in die Einstellungen und laesst
        # das Feld blinken (`_link`).
        self.text.setOpenExternalLinks(False)
        self.text.linkActivated.connect(lambda ziel: self._link(ziel))
        self._link_zurueck = None
        v.addWidget(self.text)

        self.zaehler = QLabel("")
        self.zaehler.setStyleSheet(
            f"color:{theme.MUTED}; font-size:13px; background:transparent;")
        _kopf.addWidget(self.zaehler, 0, Qt.AlignTop)
        z = QHBoxLayout()
        z.setSpacing(8)
        _ab = QPushButton(t("Cancel tour"))
        _ab.setObjectName("NavGhost")
        _ab.setIcon(icons.icon("close"))
        _ab.clicked.connect(self.abbrechen)
        z.addWidget(_ab)
        z.addStretch()
        self.zurueck_btn = QPushButton(t("Back"))
        self.zurueck_btn.setObjectName("NavGhost")
        self.zurueck_btn.clicked.connect(self.zurueck)
        z.addWidget(self.zurueck_btn)
        self.weiter_btn = QPushButton(t("Next"))
        self.weiter_btn.setObjectName("Primary")
        self.weiter_btn.setIcon(icons.icon("arrow_right"))
        self.weiter_btn.clicked.connect(self.weiter)
        z.addWidget(self.weiter_btn)
        v.addSpacing(3)
        v.addLayout(z)
        from .plan_karte import knopf_haut
        knopf_haut(_ab, "RED")
        knopf_haut(self.zurueck_btn, "CYAN")
        knopf_haut(self.weiter_btn, "AMBER", voll=True)
        # Leertaste/Enter gehoeren "Next", nicht "Cancel tour"
        _ab.setFocusPolicy(Qt.NoFocus)
        self.zurueck_btn.setFocusPolicy(Qt.NoFocus)

        self.zeigen()
        self.show()

    def _widget(self, name):
        """Element zum Schritt. "nav:xyz" meint den Eintrag in der linken
        Leiste - dort soll das Fenster stehen und dort soll es blinken
        (Nutzer, Sitzung 17: "Portfolio befindet sich das Tutorial-Fenster
        nicht neben Portfolio ... lass hier z.B. den Portfolio-Tab blinken").
        Frueher zeigten diese Schritte auf die TABELLE - das Fenster landete
        irgendwo mittig und der Rahmen umfasste die halbe Seite."""
        if not name:
            return None
        if isinstance(name, (list, tuple)):
            return [self._widget(_n) for _n in name]
        # (emm1366) "opt:<name>": ein Element, das es je nach Daten nicht zu
        # sehen gibt (Container-Karte ohne Container) - ist es
        # ausgeblendet, faellt der Schritt der Hilfe-Tour weg.
        if name.startswith("opt:"):
            name = name[4:]
        if name.startswith("nav:"):
            return (getattr(self.mw, "_nav_buttons", None) or {}).get(name[4:])
        if name.startswith("rail:"):
            # (emm1489) Eintrag der rechten Industrie-Leiste OHNE
            # hinzuschalten - die Leisten-Tour erklaert nur, sie wechselt
            # keine Seite ("bau:<n>" weiter unten schaltet um).
            if name == "rail:new":
                return getattr(self.mw, "_bau_newplan_btn", None)
            try:
                return (getattr(self.mw, "_bau_page_btns", None)
                        or [])[int(name[5:])]
            except (ValueError, IndexError):
                return None
        if name.startswith("bau:"):
            # Die vier Knoepfe der rechten Industrie-Leiste liegen in einer
            # LISTE (_bau_page_btns), nicht unter eigenen Namen.
            # UND: der Bauen-Tab hat EIGENE UNTERSEITEN (Scanner, Meine
            # Blaupausen, Meine Bauplaene, Strukturen). Der Reiterwechsel
            # allein bringt einen dort nicht hin - der Nutzer sah einen
            # blinkenden Knopf, aber die falsche Seite dahinter. Also
            # hinschalten, genau wie ein Klick es taete.
            _l = getattr(self.mw, "_bau_page_btns", None) or []
            try:
                _i = int(name[4:])
                self.mw._bau_nav(_i)
                return _l[_i]
            except (ValueError, IndexError, AttributeError):
                return None
        if name.startswith("bd:tab:"):
            # REITER IM BAUPLAN-FENSTER ueber seinen NAMEN, nicht ueber eine
            # Nummer: bei einem T1-Plan fehlt "Invention", dann verschieben
            # sich alle Nummern dahinter (gemessen).
            _d = getattr(self.mw, "_bd_dialog", None)
            try:
                if _d is None or not _d.isVisible():
                    return None
                from PySide6.QtWidgets import QTabWidget as _QTW
                _ziel = name[7:]
                for _tw in _d.findChildren(_QTW):
                    for _i in range(_tw.count()):
                        if _tw.tabText(_i).strip() == _ziel.strip():
                            _tw.setCurrentIndex(_i)   # hinschalten
                            return _tw.tabBar()
                return _d                              # Reiter fehlt: Fenster
            except RuntimeError:
                return None
        if name.startswith("plan:"):
            # (emm1358) ein Element der ERSTEN Plan-Karte in "My build
            # plans" (Rang, Balken, Schloss, Sell list, Karte). Fehlt es
            # oder ist es gerade nicht zu sehen (keine Plaene, Knopf
            # ausgeblendet), wird der Schritt ohne Rahmen gezeigt.
            try:
                return self.mw._hilfe_plan_widget(name[5:])
            except Exception:
                return None
        if name == "bd:fracht":                    # (emm1784) Karte Transport
            return getattr(getattr(self.mw, "_bd_seite", None), "fracht", None)
        if name.startswith("bd:card:"):           # (emm1784) ueber ihren Titel
            try:
                return self.mw._cl_karte_mit_titel(name[8:])
            except (AttributeError, RuntimeError):
                return None
        if name == "bd:dialog":
            # Die Bauplan-Schritte gehoeren zum EIGENEN Fenster - das Tutorial
            # soll dort stehen, nicht mittig im Hauptfenster.
            _d = getattr(self.mw, "_bd_dialog", None)
            try:
                return _d if (_d is not None and _d.isVisible()) else None
            except RuntimeError:
                return None
        return getattr(self.mw, name, None)

    # ---- Warten und Blinken --------------------------------------------
    def _in_bauplan_spalte(self, w):
        """Steckt `w` in der rechten Spalte des Bauplan-Fensters?"""
        try:
            _s = getattr(self.mw, "_bd_seite", None)
            return _s is not None and _s.rechts.isAncestorOf(w)
        except RuntimeError:              # Fenster schon zu
            return False

    def _bedingung_erfuellt(self, was):
        """Ist die Bedingung dieses Schritts erfuellt?"""
        if not was:
            return True
        if was == "bauplan_offen":
            _d = getattr(self.mw, "_bd_dialog", None)
            try:
                return _d is not None and _d.isVisible()
            except RuntimeError:
                return False
        return True

    def _warte_pruefen(self):
        _was = self.schritte[self.i][4]
        if self._bedingung_erfuellt(_was):
            self._warte.stop()
            self.weiter_btn.setEnabled(True)
            self.weiter_btn.setToolTip("")
            # Der frisch geoeffnete Bauplan soll SICHTBAR bleiben.
            if _was == "bauplan_offen":
                # BLINKEN AUS (Nutzer, Sitzung 17): "New build plan" weiter
                # blinken zu lassen laedt zum zweiten Klick ein - und der
                # oeffnet das Auswahlfenster erneut, wodurch alles wieder
                # nach hinten rutscht. Der Schritt ist getan, also Ruhe.
                self._fertig_kein_blinken = True
                self._hervorheben(None)
                _d = getattr(self.mw, "_bd_dialog", None)
                try:
                    if _d is not None and _d.isVisible():
                        _d.raise_()
                except RuntimeError:
                    pass

    def _blinken(self):
        if not self._rahmen:
            return
        self._blink_an = not self._blink_an
        _farbe = theme.AMBER if self._blink_an else "transparent"
        for _r in list(self._rahmen):
            try:
                _r.setStyleSheet(
                    f"background:transparent; border:3px solid {_farbe}; "
                    f"border-radius:{theme.RAD};")
                _r.raise_()
            except RuntimeError:
                self._blink.stop()

    # ---- Ablauf -------------------------------------------------------
    def zeigen(self):
        name, titel, text, tab, warten = self.schritte[self.i]
        self.titel.setText(titel)
        # (emm1394) Verweise im Text in der Akzentfarbe - die Vorgabe (blau)
        # ist auf dem dunklen Fenster kaum zu lesen.
        self.text.setText(str(text).replace(
            "<a href=", "<a style=\"color:%s;\" href=" % theme.AMBER))
        # (emm1394) NACH EINEM SPRUNG IN DIE EINSTELLUNGEN zurueck auf die
        # Seite der Tour, sobald der naechste Schritt gezeigt wird.
        if not tab and getattr(self, "_link_zurueck", None):
            tab = self._link_zurueck
        self._link_zurueck = None
        self.zaehler.setText(f"{self.i + 1} / {len(self.schritte)}")
        self.zurueck_btn.setEnabled(self.i > 0)
        self.weiter_btn.setText(
            t("Finish") if self.i == len(self.schritte) - 1 else t("Next"))
        # LETZTER SCHRITT: den Bauplan zumachen (Nutzer, Sitzung 17: "schliesse
        # den Bauplan wieder und lass mich zurueck ins Portfolio kommen").
        # Sonst endet die Tour hinter einem Fenster, das man erst wegklicken
        # muss.
        # (emm1358) NUR DIE GROSSE TOUR schliesst am Ende den Bauplan -
        # eine Hilfe-Tour ("help:...") laesst ein offenes Bauplan-Fenster
        # in Ruhe.
        # (emm1784) Auch ein Schritt, der NACH dem Bauplan ins Hauptfenster
        # fuehrt ("My build plans"), macht ihn zu - er laege sonst davor.
        if not self.ist_hilfe and (
                self.i == len(self.schritte) - 1
                or (tab and any(_st[4] == "bauplan_offen"
                                for _st in self.schritte[:self.i]))):
            _d = getattr(self.mw, "_bd_dialog", None)
            try:
                if _d is not None and _d.isVisible():
                    # ERST UMHAENGEN, DANN SCHLIESSEN (Nutzer-Fund Sitzung 17:
                    # "wenn ich auf Finish klicke, friert alles ein"). Ab
                    # Schritt 9 haengt die Tour AM BAUPLAN - wird der
                    # geschlossen, nimmt er sein Kind mit ins Grab, und der
                    # naechste Klick lief auf ein abgeraeumtes Objekt.
                    if self.parent() is _d:
                        self.setParent(self.mw, self.windowFlags())
                        self.show()
                    _d.close()
            except RuntimeError:
                pass
        if tab:
            try:
                self.mw._go_tab(tab)
            except Exception:
                pass
        # KURSVERLAUF OHNE ITEM IST LEER (Nutzer): dann versteht niemand, was
        # der Reiter zeigt. Also das erste Item aus dem Portfolio eintragen -
        # echte Daten des Nutzers, nichts Erfundenes.
        if tab == "market":
            try:
                self.mw._tutorial_kursverlauf_beispiel()
            except Exception:
                pass
        self._fertig_kein_blinken = False
        self._hervorheben(self._widget(name))
        # "Weiter" sperren, solange die Aktion aussteht.
        if warten and not self._bedingung_erfuellt(warten):
            self.weiter_btn.setEnabled(False)
            self.weiter_btn.setToolTip(
                t("Do the highlighted step first \u2013 then this continues by "
                  "itself."))
            self._warte.start()
        else:
            self._warte.stop()
            self.weiter_btn.setEnabled(True)
            self.weiter_btn.setToolTip("")
        QTimer.singleShot(0, self._fenster_ordnen)

    def _link(self, ziel):
        """Ein angeklickter Verweis im Text (emm1394). "settings:<Feld>":
        auf die Einstellungen schalten, das Feld ins Bild holen und mit dem
        Rahmen der Tour blinken lassen. Der naechste Schritt schaltet zurueck
        auf die Seite der Tour. -> True, wenn das Ziel gefunden wurde."""
        ziel = str(ziel or "")
        if not ziel.startswith("settings:"):
            return False
        feld = getattr(self.mw, ziel[9:], None)
        if feld is None:
            return False
        try:
            self.mw._go_tab("settings")
        except Exception:
            return False
        try:
            from PySide6.QtWidgets import QScrollArea
            _p = feld.parentWidget()
            while _p is not None and not isinstance(_p, QScrollArea):
                _p = _p.parentWidget()
            if _p is not None:
                _p.ensureWidgetVisible(feld)
        except RuntimeError:
            pass
        if self.ist_hilfe:
            self._link_zurueck = str(self.zweig)[5:]
        self._fertig_kein_blinken = False
        self._hervorheben(feld)
        QTimer.singleShot(0, self._fenster_ordnen)
        return True

    def weiter(self):
        if self.i >= len(self.schritte) - 1:
            self.abbrechen(fertig=True)
            return
        self.i += 1
        self.zeigen()

    def zurueck(self):
        if self.i > 0:
            self.i -= 1
            self.zeigen()

    def abbrechen(self, fertig=False):
        self._blink.stop()
        self._warte.stop()
        self._folgen.stop()
        self._hervorheben(None)
        try:
            self.mw._tutorial = None
        except Exception:
            pass
        _zweig, _mw = self.zweig, self.mw
        self.hide()
        self.deleteLater()
        # (emm1358) nach einer Hilfe-Tour wird KEINE andere Tour angeboten.
        if fertig and not str(_zweig).startswith("help:"):
            # NICHT AUS DEM KLICK HERAUS: der Knopf gehoert zu diesem Fenster,
            # das gerade abgeraeumt wird - ein modales Fenster von hier aus zu
            # oeffnen liess das Programm haengen (Nutzer-Fund Sitzung 17).
            QTimer.singleShot(0, lambda: _mw._tutorial_anderer_zweig(_zweig))

    # ---- Hervorheben und Platzieren ------------------------------------
    def _reiter_zeigen(self, w):
        """Ist `w` die Seite eines Reiters, der nicht vorn steht: nach vorn
        holen (emm1680 - "Orders running out" und "Favourites" bekamen sonst
        keinen Rahmen). Der naechste Schritt stellt den Reiter zurueck."""
        _st = w.parentWidget()
        _tw = _st.parentWidget() if _st is not None else None
        if (isinstance(_tw, QTabWidget) and _tw.indexOf(w) >= 0
                and _tw.currentWidget() is not w):
            self._reiter_vorher = (_tw, _tw.currentIndex())
            _tw.setCurrentWidget(w)

    def _reiter_zurueck(self):
        _v, self._reiter_vorher = getattr(self, "_reiter_vorher", None), None
        if _v is not None:
            try:
                _v[0].setCurrentIndex(_v[1])
            except RuntimeError:
                pass

    def _hervorheben(self, w):
        """Rahmen UEBER die Elemente legen, nicht in ihren Stil schreiben.

        WARUM KEIN STYLESHEET (Nutzer-Fund Sitzung 17): ein `border:` im Stil
        einer TABELLE vererbt sich auf JEDE ZELLE - die Sell list stand
        komplett gelb umrandet da und die Item-Bilder waren weg.

        `w` darf eine LISTE sein: manche Schritte haengen an MEHREREN
        Bedienelementen (Nutzer: "lass beide Dropdowns blinken", "lass auch
        den Hub mitblinken") - dann blinken alle zugleich.
        """
        self._blink.stop()
        for _r in (self._rahmen or []):
            try:
                _r.hide()
                _r.setParent(None)
                _r.deleteLater()
            except RuntimeError:
                pass
        self._rahmen, self._hervor = [], []
        self._reiter_zurueck()
        for _w in ([w] if w is not None and not isinstance(w, (list, tuple))
                   else list(w or [])):
            if _w is None:
                continue
            try:
                # (emm1362) EIN AUSGEBLENDETES ELEMENT BEKOMMT KEINEN RAHMEN
                # (z. B. die Trefferzeile, solange sie leer ist) - der
                # Rahmen laege sonst an einer alten Stelle. Der Schritt
                # wird trotzdem gezeigt.
                self._reiter_zeigen(_w)
                if _w.isHidden():
                    continue
                # (emm1679) steckt es in der rechten Spalte einer Seite,
                # wird sie aufgeklappt und dorthin gerollt
                from .seiten_aufbau import in_spalte_zeigen
                in_spalte_zeigen(_w)
                # AN DAS FENSTER DES ELEMENTS, nicht immer ans Hauptfenster:
                # ein Element im Bauplan-Fenster braucht seinen Rahmen DORT,
                # sonst laege er hinter dem Bauplan (Nutzer-Fund).
                _r = QWidget(_w.window())
                _r.setAttribute(Qt.WA_TransparentForMouseEvents, True)
                _r.setGeometry(rahmen_um(_w))
                _r.show()
                _r.raise_()
                self._rahmen.append(_r)
                self._hervor.append(_w)
            except RuntimeError:
                continue
        if self._rahmen:
            self._blink_an = True
            self._blinken()
            self._blink.start()

    def _schritt_fehlt(self, st):
        """Nennt der Schritt Elemente, und es gibt KEINES davon (emm1365)?

        OHNE NEBENWIRKUNG - `_widget` schaltet Reiter und Seiten um, das
        darf beim Aussortieren nicht passieren. Schritte auf Reiter und
        Fenster ("nav:", "bau:", "bd:") bleiben immer. Ein nur gerade
        AUSGEBLENDETES Element (leere Trefferzeile) zaehlt als vorhanden;
        bei den Teilen einer Plan-Karte heisst ausgeblendet dagegen "diese
        Karte hat den Knopf nicht"."""
        _n = st[0]
        if not _n:
            return False
        _namen = list(_n) if isinstance(_n, (list, tuple)) else [_n]
        # (emm1784) EIN TAB, DEN DIESER BAUPLAN NICHT HAT (T1: kein
        # "Invention"): der Schritt der Hilfe faellt weg - vorher erklaerte
        # sie ihn trotzdem und zeigte auf das ganze Fenster.
        for _x in _namen:
            if str(_x).startswith("bd:tab:"):
                try:
                    _tw = getattr(self.mw, "_bd_tabs_w", None)
                    if _tw is not None and not any(
                            _tw.isTabVisible(_i)
                            and _tw.tabText(_i).strip() == str(_x)[7:].strip()
                            for _i in range(_tw.count())):
                        return True
                except RuntimeError:
                    pass
        for _x in _namen:
            if str(_x).startswith(("nav:", "bau:", "bd:", "rail:")):
                return False
            try:
                if str(_x).startswith("opt:"):
                    _w = getattr(self.mw, str(_x)[4:], None)
                    if _w is not None and not _w.isHidden():
                        return False
                elif str(_x).startswith("plan:"):
                    _w = (getattr(self.mw, "_hilfe_plan", None) or {}).get(
                        str(_x)[5:])
                    if _w is not None and not _w.isHidden():
                        return False
                else:
                    _w = getattr(self.mw, _x, None)
                    if _w is not None:
                        _w.isHidden()       # geloeschtes Qt-Objekt wirft
                        return False
            except RuntimeError:
                continue
        return True

    def _hilfe_knopf_sichtbar(self):
        """Der "?"-Knopf, der diese Hilfe-Tour gestartet hat - None, wenn
        es keine Hilfe-Tour ist oder er gerade nicht zu sehen ist (emm1363)."""
        if not getattr(self, "ist_hilfe", False):
            return None
        _k = (getattr(self.mw, "_hilfe_knoepfe", None) or {}).get(
            str(self.zweig)[5:])
        try:
            return _k if (_k is not None and _k.isVisible()) else None
        except RuntimeError:
            return None

    def _platzieren(self, vor=False):
        def _sichtbar(w):
            try:
                return w is not None and w.isVisible()
            except RuntimeError:
                return False
        """Neben das erste hervorgehobene Element - in BILDSCHIRM-Koordinaten.

        Frueher wurde INNERHALB des Hauptfensters gerechnet. Sobald ein
        eigenes Fenster (Bauplan) im Spiel war oder der Nutzer das Hauptfenster
        verschob, stimmte nichts mehr (Nutzer-Fund Sitzung 17).
        """
        try:
            self.adjustSize()
            _b, _h = self.width(), self.height()
            # UNTER DAS UNTERSTE Element stellen (Nutzer, Sitzung 17: "das
            # Tutorial verdeckt den Einkaufswagen-Knopf"). Unter dem ERSTEN
            # zu stehen verdeckte alles, was darunter lag und ebenfalls zum
            # Schritt gehoert.
            _sicht = [w for w in (self._hervor or []) if _sichtbar(w)]
            _anker = (max(_sicht, key=lambda w: w.mapToGlobal(
                QPoint(0, w.height())).y()) if _sicht else None)
            # (emm1363) HILFE-TOUR OHNE EIGENES ELEMENT (Einleitung,
            # Schluss, oder der Schritt meint das GANZE Fenster): das Popup
            # steht beim "?"-Knopf, der es gestartet hat - nicht mehr in
            # der Fenstermitte bzw. unter dem Fenster (unten links).
            _hk = None
            if getattr(self, "ist_hilfe", False) and (
                    _anker is None or _anker.isWindow()):
                _hk = self._hilfe_knopf_sichtbar()
            if _hk is not None:
                _win = _hk.window()
                _r = _win.frameGeometry()
                _g = _hk.mapToGlobal(QPoint(0, 0))
                x, y = lage_am_hilfe_knopf(
                    _g.x(), _g.y(), _hk.width(), _hk.height(), _b,
                    None if _hk.isWindow() else (_r.left(), _r.width()))
            elif _anker is not None:
                _win = _anker.window()
                _r = _win.frameGeometry()
                _p = _anker.mapToGlobal(QPoint(0, _anker.height() + 8))
                x, y = _p.x(), _p.y()
                # SEITENLEISTE: DANEBEN STATT DARUNTER (Nutzer, 15.09.2026:
                # "Tutorial verdeckt Production Steps, das Tutorialfenster
                # muesste weiter links sein, damit man die rechte Sidebar
                # komplett sehen kann").
                #
                # "Unter den Anker" ist die richtige Regel, solange der Anker
                # in der breiten Mitte sitzt - darunter ist dann Platz. Sitzt
                # er aber in der schmalen Leiste RECHTS, ist unter ihm der
                # Rest genau dieser Leiste, und die Tour deckt zu, worueber
                # sie gerade spricht. Dann gehoert sie links DANEBEN, auf
                # Hoehe des Ankers.
                #
                # DIE GRENZE IST DAS RECHTE DRITTEL des Fensters, nicht die
                # Haelfte: die Leiste ist schmal, die Mitte soll weiter die
                # bewaehrte Platzierung behalten.
                #
                # NUR IM BAUPLAN-FENSTER (Nutzer-Befund 16.09.2026, Schritt
                # 7/15): im HAUPTFENSTER schob dieselbe Regel die Tour nach
                # links - mitten unter das modale "New build plan"-Fenster,
                # das dort aufgeht. Vorher stand sie am rechten Rand und war
                # frei. Die Regel war fuer die schmale Sidebar IM Bauplan
                # gedacht, wo unter dem Anker wirklich nur mehr Sidebar
                # kommt; in der Werkzeugleiste des Haupttools ist darunter
                # Platz. Also gilt sie dort auch nur.
                _a_links = _anker.mapToGlobal(QPoint(0, 0))
                # EIN MODALES FENSTER LIEGT IMMER OBEN (Nutzer-Screenshot
                # 16.09.2026: "jetzt haengt es wieder hinter dem New-build-
                # plan-Fenster"). Bei Schritt 7/15 wandert der Anker in das
                # kleine Such-Fenster (`dlg.exec()`), sobald es offen ist.
                # Egal WO die Tour dann relativ zum Anker steht - steht sie
                # im Bereich dieses Fensters, ist sie verdeckt.
                #
                # DESHALB NICHT AM ANKER AUSRICHTEN, SONDERN AM FENSTER:
                # unter den ganzen Dialog. Dort ist sie frei, und der Blick
                # geht ohnehin von der Eingabe nach unten zur Erklaerung.
                _modal = False
                try:
                    _modal = bool(_win.isModal()) and _win is not self.mw
                except (AttributeError, RuntimeError):
                    _modal = False
                if _modal:
                    # ERST DARUNTER, sonst RECHTS, sonst LINKS: was auf den
                    # Bildschirm passt. Nur "darunter" waere zu wenig - sitzt
                    # der Dialog weit unten, schoebe die Bildschirm-Grenze die
                    # Tour gleich wieder in ihn hinein.
                    _sm = _win.screen()
                    _gm = _sm.availableGeometry() if _sm else _r
                    if _r.bottom() + 8 + _h <= _gm.bottom() - 8:
                        x, y = _r.left(), _r.bottom() + 8
                    elif _r.right() + 12 + _b <= _gm.right() - 8:
                        x, y = _r.right() + 12, _r.top()
                    else:
                        x, y = _r.left() - _b - 12, _r.top()
                elif (_win is not self.mw and _r.width() > 0
                        and (_a_links.x() >= _r.left() + (_r.width() * 2) // 3
                             # (emm1694) im kleinen Fenster beginnt die
                             # rechte Spalte schon frueher
                             or self._in_bauplan_spalte(_anker))):
                    x, y = _a_links.x() - _b - 12, _a_links.y()
                # (emm1365) HILFE-TOUR: UNTER DEM ELEMENT IST KEIN PLATZ
                # MEHR IM FENSTER (Liste, Kartenfeld, Seitenleiste) - dann
                # in seine untere rechte Ecke bzw. daneben, statt an den
                # unteren Fensterrand.
                if (getattr(self, "ist_hilfe", False) and not _modal
                        and y + _h > _r.bottom()):
                    x, y = lage_bei_grossem_element(
                        _a_links.x(), _a_links.y(), _anker.width(),
                        _anker.height(), _b, _h, _r.left(), _r.bottom())
            else:
                _win = (getattr(self.mw, "_bd_dialog", None)
                        if self._schritt_im_bauplan() else None) or self.mw
                try:
                    if not _win.isVisible():
                        _win = self.mw
                except RuntimeError:
                    _win = self.mw
                _r = _win.frameGeometry()
                x, y = _r.center().x() - _b // 2, _r.center().y() - _h // 2
            # (emm1680) DAS ELEMENT STECKT IN DER RECHTEN SPALTE EINER SEITE:
            # links neben die Spalte, auf seine Hoehe. Darunter laegen die
            # naechsten Karten, und am Fensterrand ragte das Popup hinaus.
            if _hk is None and _anker is not None:
                from .seiten_aufbau import spalte_von
                _sp1680 = spalte_von(_anker)
                if _sp1680 is not None:
                    _erst = min(_sicht, key=lambda w: w.mapToGlobal(
                        QPoint(0, 0)).y() if spalte_von(w) else 10 ** 6)
                    x = _sp1680.mapToGlobal(QPoint(0, 0)).x() - _b - 16
                    y = min(_erst.mapToGlobal(QPoint(0, 0)).y(),
                            _r.bottom() - _h - 12)
            # (emm1489) TOUR EINER SEITENLEISTE: neben die Leiste, auf
            # Hoehe des Eintrags (bzw. des "?"-Knopfs bei Einleitung und
            # Schluss) - s. `lage_neben_leiste`.
            _bez1489 = _hk if _hk is not None else _anker
            if _bez1489 is not None:
                _le1489 = _bez1489.parentWidget() or _bez1489
                _nl1489 = lage_neben_leiste(
                    str(getattr(self, "zweig", "")),
                    _le1489.mapToGlobal(QPoint(0, 0)).x(), _le1489.width(),
                    _bez1489.mapToGlobal(QPoint(0, 0)).y(), _b)
                if _nl1489 is not None:
                    x, y = _nl1489
            # Im sichtbaren Bereich HALTEN - notfalls am Bildschirm.
            _scr = self.screen() or _win.screen()
            _sg = _scr.availableGeometry() if _scr else _r
            x = max(_sg.left() + 8, min(x, _sg.right() - _b - 8))
            y = max(_sg.top() + 8, min(y, _sg.bottom() - _h - 8))
            self.move(x, y)
            # NUR BEIM SCHRITTWECHSEL nach vorn holen. Ein raise_() alle
            # 200 ms zog das BESITZERFENSTER mit hoch - der Bauplan rutschte
            # dadurch hinter das Haupttool und liess sich nicht mehr nach
            # vorne holen (Nutzer-Fund Sitzung 17).
            if vor:
                # Erst das Fenster des Ankers, dann die Tour darueber.
                try:
                    if _anker is not None and _anker.window() is not self.mw:
                        _anker.window().raise_()
                except RuntimeError:
                    pass
                self.raise_()
        except Exception:
            pass

    def _zielfenster(self):
        """Das Fenster, zu dem der aktuelle Schritt gehoert.

        AM ELEMENT ABLESEN, nicht am Namen (Nutzer-Fund Sitzung 17: "ab 9/15
        verschwindet der Bauplan wieder"). Schritte wie
        `_bd_karte_bauenkaufen` oder `_bd_save_btn` zeigen auf Elemente IM
        BAUPLAN, heissen aber nicht "bd:" - nach dem Namen zu gehen war eine
        Abkuerzung, die genau hier danebenging.
        """
        # DER SCHRITT, DER DEN BAUPLAN OEFFNET, GEHOERT DANACH DEM BAUPLAN
        # (Nutzer-Screenshot 16.09.2026: die Tour lag hinter dem Bauplan).
        #
        # WARUM DIE WIDGET-SCHLEIFE HIER NICHT REICHT: Schritt 7/15 hebt
        # "New build plan" hervor - einen Knopf im HAUPTFENSTER. Der ist
        # sichtbar, also gewann er unten und die Tour blieb am Haupttool
        # haengen, obwohl der Bauplan laengst davor stand. Auch der
        # Rueckfall weiter unten griff nicht: der sieht nur die Schritte VOR
        # dem aktuellen.
        #
        # SOBALD DIE BEDINGUNG ERFUELLT IST, ist die Aufgabe dieses Schritts
        # erledigt und der Nutzer schaut auf den Bauplan - dorthin gehoert
        # dann auch die Tour. Bewusst NUR fuer diese eine Bedingung: ein
        # Schritt, der auf etwas anderes wartet, behaelt sein Fenster.
        try:
            if self.schritte[self.i][4] == "bauplan_offen":
                _d0 = getattr(self.mw, "_bd_dialog", None)
                if _d0 is not None and _d0.isVisible():
                    return _d0
        except (RuntimeError, AttributeError, IndexError):
            pass
        for _w in (self._hervor or []):
            try:
                if _w is not None and _w.isVisible():
                    return _w.window()
            except RuntimeError:
                continue
        # RUECKFALL: sind wir NACH dem Schritt "Bauplan oeffnen" und ein
        # Bauplan ist offen, gehoert der Schritt dorthin - auch wenn sein
        # Element gerade nicht auffindbar ist. GEMESSEN: ein gemerkter Knopf
        # kann auf ein ALTES Bauplan-Fenster zeigen (unsichtbar); ohne diesen
        # Rueckfall landete die Tour am Haupttool und schob den Bauplan
        # nach hinten (Nutzer-Fund 14/15, Sitzung 17).
        _nach_oeffnen = any(st[4] == "bauplan_offen"
                            for st in self.schritte[:self.i])
        if _nach_oeffnen or self._schritt_im_bauplan():
            _d = getattr(self.mw, "_bd_dialog", None)
            try:
                if _d is not None and _d.isVisible():
                    return _d
            except RuntimeError:
                pass
        return self.mw

    def _fenster_ordnen(self):
        """Beim Schrittwechsel: die Tour an das Fenster HAENGEN, um das es
        geht, dann beide nach vorn.

        WARUM UMHAENGEN (Nutzer-Fund Sitzung 17): ein Werkzeugfenster zieht
        beim Nach-vorn-Holen seinen BESITZER mit. Blieb die Tour am Haupttool
        haengen, drueckte sie den Bauplan bei jedem "Weiter" wieder nach
        hinten - "es heftet sich nicht auf die Bauplan-Ebene".
        """
        _ziel = self._zielfenster()
        # WOHIN ZULETZT GEORDNET WURDE - Grundlage fuer `_nachfuehren`:
        # aendert sich das Zielfenster MITTEN in einem Schritt (der Nutzer
        # oeffnet den Bauplan), muss die Tour mit. Ohne den Merker liefe
        # entweder gar nichts oder ein Dauer-raise_() (Sitzung 17: das zog
        # den Bauplan bei jedem Tick nach hinten).
        self._letztes_ziel = _ziel
        try:
            if self.parent() is not _ziel:
                _flags = self.windowFlags()
                self.setParent(_ziel, _flags)   # nimmt das Fenster mit
                self.show()
        except (RuntimeError, TypeError):
            pass
        try:
            if _ziel is not self.mw:
                _ziel.raise_()
                _ziel.activateWindow()
        except RuntimeError:
            pass
        self._platzieren(vor=True)

    def _schritt_im_bauplan(self):
        # (emm1363) DIE HILFE-TOUR DES BAUPLAN-FENSTERS SPIELT GANZ IM
        # BAUPLAN - auch ihre Schritte ohne eigenes Element. Sonst holte
        # ein solcher Schritt das Hauptfenster nach vorn und der Bauplan
        # rutschte dahinter (Nutzer-Bild 11.12.2026, Schritt 12/17).
        if getattr(self, "zweig", "") == "help:buildplan":
            return True
        _n = self.schritte[self.i][0]
        return isinstance(_n, str) and _n.startswith("bd:")

    def _nachfuehren(self):
        """Rahmen und Fenster den Elementen hinterherziehen (Zeitgeber)."""
        # DAS FENSTER KANN SICH MITTEN IM SCHRITT AENDERN (Nutzer-Befund
        # 16.09.2026): Schritt 7/15 wartet darauf, dass der Nutzer den
        # Bauplan oeffnet. Der geht dann VOR der Tour auf, und sie
        # verschwindet dahinter - bis zum naechsten "Weiter", denn nur der
        # Schrittwechsel hat bisher umgehaengt.
        #
        # NUR BEI ECHTEM WECHSEL, nicht bei jedem Tick: ein Dauer-raise_()
        # zieht das Besitzerfenster mit hoch und drueckte den Bauplan wieder
        # nach hinten (Sitzung 17, derselbe Nutzer, derselbe Schritt).
        try:
            _jetzt = self._zielfenster()
            if _jetzt is not getattr(self, "_letztes_ziel", None):
                self._fenster_ordnen()
                return
        except Exception:
            pass
        try:
            # SPAETER AUFTAUCHENDE ELEMENTE MITNEHMEN: der "Open"-Knopf gibt
            # es erst, wenn das Auswahlfenster offen ist. Ohne das bliebe er
            # stumm, obwohl der Schritt genau ihn meint (Nutzer, Sitzung 17).
            if getattr(self, "_fertig_kein_blinken", False):
                return          # Schritt erledigt - nichts mehr hervorheben
            _soll = [w for w in
                     (self._widget(self.schritte[self.i][0]) or [])
                     if w is not None] if isinstance(
                         self.schritte[self.i][0], (list, tuple)) else None
            if _soll is not None and len(_soll) != len(self._hervor):
                self._hervorheben(_soll)
                self._platzieren()
                return
        except Exception:
            pass
        try:
            for _r, _w in zip(list(self._rahmen), list(self._hervor)):
                try:
                    if not _w.isVisible():
                        _r.hide()
                        continue
                    _r.setGeometry(rahmen_um(_w))
                    _r.show()
                    _r.raise_()
                except RuntimeError:
                    continue
            self._platzieren()
        except Exception:
            pass
