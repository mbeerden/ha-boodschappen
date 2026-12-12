# Boodschappen voor Home Assistant

Een eenvoudige boodschappenlijst per winkel bovenop [Grocy](https://grocy.info), gemaakt voor gebruik in de winkel op je telefoon.

- **Lijst per winkel** (één per Grocy-boodschappenlijst), gesorteerd op looproute via de Grocy-productgroepen (`01 …`, `02 …`).
- **Afvinken zet een product in je mandje**; terugzetten kan altijd. Aan het einde van je winkelsessie tik je op **Afronden**: een overzicht van alles in je mandje, waar je aantallen aanpast, iets terugzet of een vergeten product toevoegt. **Klaar** boekt alles in één keer in de Grocy-voorraad. Rond je na 3 uur nog niet af, dan krijg je een melding.
- **Winkelmodus** (knop rechtsboven, per apparaat onthouden): compacte lijst zonder toevoegbalk, favorieten en aanbiedingen, met een **+**-knop onderaan die een toevoegvenster opent. Handig bij een split screen in de winkel.
- **Snel toevoegen** met gewone tekst (`2 komkommer`, `melk`), slim gekoppeld aan Grocy-producten.
- **Vaak gekocht**: je meest gekochte producten van de laatste 8 weken met één tik op de lijst; vastpinnen en verbergen kan.
- **Vaste verse boodschappen**: producten met een Grocy-gebruikersveld `wekelijks` (getal) komen met één actie op de lijst.
- **Tekorten**: producten onder de minimumvoorraad op de lijst van hun winkel.
- **Nieuw product vanuit de lijst**: typ je iets wat nog niet in Grocy staat, dan maak je het met één tik aan, met vak (looproute) en winkel (voorstel via de AI-taak). Losse tekst op de lijst kun je ook alsnog omzetten.
- **Productdetails (ⓘ)**: naam, vak, winkel, voorraad in huis, minimumvoorraad en vaste weekhoeveelheid aanpassen; **Op** zet de voorraad op 0 en het product op de lijst.
- **Aanbiedingen** (inklapbaar onder de lijst; producten op je lijst die in de aanbieding zijn krijgen een label *actie*): een paar keer per dag worden de aanbiedingen van Lidl (via de integratie [ha-lidl](https://github.com/FaserF/ha-lidl), incl. Lidl Plus-coupons en volgende week) en Jumbo (jumbo.com) gekoppeld aan je vaste producten, met je normale prijs en een inslaadvoorstel op basis van verbruik en houdbaarheid. Koppelen gebeurt met een AI-taak (`ai_task`, bijv. Google Gemini). Jumbo wordt volledig gelezen (ook wat de pagina pas later laadt). Vers/diepvries en vlees/vega worden extra gecontroleerd en met *Klopt niet* leer je een foute koppeling af. Niet-geactiveerde coupons tellen niet als actie; in de winkelmodus op de Lidl-lijst (of met de service `boodschappen.coupons_activeren`) worden de gewone coupons geactiveerd via de knop van ha-lidl. Keuzecoupons kies je zelf in de Lidl-app. De normale prijs komt waar mogelijk van je eigen bonnetjes.
- **Bonnetjes**: actie `boodschappen.bon_verwerken` zet de betaalde prijs op de afgeronde aankopen van rond de bondatum (ook als je de bon later toevoegt) en boekt zelf **nooit** voorraad. Wat op de bon staat maar niet was afgevinkt, zie je in een pop-up vanuit de melding; daar kies je wat alsnog in de voorraad moet. Onbekende bonregels staan klaar om te koppelen op *Boodschappen → Bonnetjes*. Koppelingen (inclusief "stuks per bonregel") worden onthouden.

- **Eten** (aparte pagina `/eten`): recepten, weekmenu en beoordelingen, zonder losse receptenapp.
  - *Recepten* toevoegen via een link, geplakte tekst of zelf invullen. Van een website (schema.org-recept) worden ingrediënten en bereiding **letterlijk overgenomen**; de AI-taak koppelt alleen de ingrediënten aan je Grocy-producten en vertaalt een recept dat niet Nederlands is.
  - *Bronnen* (📚 rechtsboven): websites, kookboeken of 'anders', elk aan of uit te zetten, met per bron het aantal recepten en de gemiddelde score. Een nieuwe website wordt nagekeken (naam, kan ik er recepten van lezen, kan ik erin zoeken). Bij elk recept zie je de herkomst en kun je die zelf koppelen.
  - *Ontdek* (🔎): zoek recepten in je bronnen via de sitemap (zonder wens een willekeurige greep), of laat **✨ Gemini kiezen** op basis van je wens, het gezin, de voorraad en de aanbiedingen. Gemini kiest alleen uit echt gevonden links. Een gekozen recept wordt letterlijk overgenomen.
  - *Aanpassen met Gemini*: in een recept, met een eigen wens of een snelknop (vegetarisch, sneller, voor 6 personen...). Je ziet eerst wat er verandert en bewaart het als **variant** of vervangt het origineel (met ongedaan maken).
  - *Foto*: een recept uit een kookboek of tijdschrift overnemen met een foto van de pagina.
  - *Kwaliteitscheck*: bij elk recept zie je wat er ontbreekt (geen kruiden of andere smaakmakers, weinig ingrediënten, ingrediënten die niet in de bereiding voorkomen, een erg korte of ontbrekende bereiding). Het filter *Controleren* toont alles wat nog nagekeken moet worden.
  - *Dag voor dag plannen* (✨ in het weekmenu, of *Stel voor* bij een lege dag): loop de week dag voor dag door. Per dag kies je wie er mee-eet en wat Gemini meeneemt: **kijk naar de voorraad**, **lekker snel** (max. 30 min) en **in de aanbieding**. Onder *Recepten uit* kies je *Mijn bibliotheek* en/of één of meer bronnen (bijv. alleen Ottolenghi); zet je de bibliotheek uit, dan kijkt Gemini alleen naar recepten van die websites. Je krijgt 3 opties. Met **Plan in** komt het gerecht in de agenda en opent het controlescherm voor de boodschappen (rekening houdend met wat al voor andere dagen gereserveerd is). Kies je later iets anders of verwijder je de maaltijd, dan gaat wat hij op de lijst zette er weer af.
  - *Bronindex*: van elke websitebron houdt de integratie op de achtergrond een index bij: alle receptlinks (wekelijks bijgewerkt) en per recept de titel, tijd, vega en ingrediënten (hooguit 3000 recepten per bron, rustig één pagina per paar seconden). Daardoor hoeft na een herstart niets opnieuw ingelezen te worden, filtert *Lekker snel* echt op tijd, sorteren voorraad en aanbiedingen op ingrediënten en zie je bij bronrecepten tijd en labels. De stand staat bij *Bronnen*, met *Opnieuw indexeren*. De bereiding wordt niet bewaard; die komt pas bij *Plan in* van de site.
  - *Meekijken*: tijdens het zoeken zie je in een venster welke stappen Gemini doet en een samenvatting van zijn redenering, live. Daarvoor gebruikt de integratie de API-sleutel van de *Google Generative AI*-integratie; is die er niet, dan valt hij terug op de AI-taak (zonder live redenering).
  - *Weekvoorstel* (vervangen door dag voor dag): een eerder gemaakt voorstel voor een hele week blijft te bekijken en goed te keuren tot je het weggooit.
  - *Leren van feedback*: 👍 wel lekker, ⚡ lekker snel, 👎 niet lekker (nooit meer voorstellen) en 🕒 teveel werk, in het voorstel, bij een recept en na het eten.
  - *Boodschappen controleren*: na het plannen (ook bij dag voor dag) en via 🛒 op de dagkaart kies je wat op de lijst komt. Niet-gekoppelde ingrediënten koppel je daar aan een bestaand of nieuw Grocy-product, of je zet ze op 'altijd in huis'.
  - *Benodigde producten*: na akkoord komen de maaltijden in een agenda naar keuze (bijv. een gedeelde Google-agenda) en zie je eerst een overzicht per winkel (nodig, in huis, al op de lijst) voordat je met één knop alles op de boodschappenlijsten zet.
  - *Profielen*: per persoon dieet, allergieën, wat iemand niet eet, lievelingskost, kind (halve portie) en wanneer iemand mee-eet (altijd, vaste dagen of om de week verschillend); per weekdag de standaard; kookstijl en afwisseling.
  - *Aanpassen met de AI*: per dag (in het voorstel of al gepland) een wens opgeven, bijv. "een ovenschotel". De AI kiest een passend recept of schrijft een nieuw recept, dat pas in je bibliotheek komt als je het voorstel goedkeurt of de suggestie toepast.
  - *Geen maaltijd*: markeer een dag waarop jullie niet koken; komt zo in de agenda, zonder boodschappen.
  - De agenda blijft bruikbaar op je telefoon: verschuif of verwijder je daar een maaltijd, dan neemt de planning dat over. Events zonder kenmerk (zelf ingevoerd) zie je ook en kun je aan een recept koppelen.
  - *Koken*: stap-voor-stap weergave voor een tablet in de keuken (scherm blijft aan), porties schalen.
  - *Beoordelen*: per persoon een score na de maaltijd; telt mee in volgende voorstellen.

- **Klusjes** (aparte pagina `/klusjes`): huishoudtaken op een bord met vier kolommen.
  - *Backlog*, *Gepland*, *In behandeling* en *Klaar*; op de telefoon als tabbladen, op een groot scherm naast elkaar. *Klaar* toont alleen de laatste dagen (instelbaar), de geschiedenis blijft bewaard.
  - *Eenmalig of terugkerend* (elke x dagen, weken, maanden of jaren). Rond je een terugkerend klusje af, dan kies je meteen de volgende datum (voorstel: vandaag + interval, met ±1 week); het klusje staat dan weer in *Gepland*. Per ongeluk afgerond? *Terugzetten* haalt het vervolg weer weg.
  - *Volgorde*: sleep een klusje aan het greepje (⠿) omhoog of omlaag; bovenaan is het belangrijkst. Op een breed scherm kun je het ook naar een andere kolom slepen.
  - *Agenda*: geplande klusjes staan als afspraak in een agenda naar keuze (bijv. een gedeelde Google-agenda), met tijd of als hele dag. Verschuif je de afspraak op je telefoon, dan neemt het klusje de nieuwe datum over; verwijder je hem, dan gaat het klusje terug naar de backlog.
  - *Per persoon*: klusjes toewijzen en filteren; elke dag op een vaste tijd een melding op de telefoon met de klusjes van vandaag en wat te laat is. Per persoon kies je de telefoon en of die ook de klusjes zonder persoon krijgt.
  - *Overnemen uit de agenda*: herhalende afspraken (bijv. onderhoudstaken) worden met één keer kiezen terugkerende klusjes, met interval, tijd en laatste keer; de oude reeks kan meteen uit de agenda.
  - Entiteit `todo.klusjes` met de open klusjes (attributen `vandaag`, `te_laat`, `backlog`, `gepland`, `bezig`), zodat je met Assist een klusje toevoegt of afvinkt en het op een dashboard kunt tonen.

Daarnaast maakt de integratie `todo`-entiteiten per winkel, zodat de lijsten ook werken in de standaard To-do-weergave en met Assist ("zet melk op Boodschappen Lidl").

## Installatie

1. HACS → Integraties → menu → *Aangepaste repositories* → deze repository toevoegen als *Integratie*.
2. *Boodschappen* installeren en Home Assistant herstarten.
3. Instellingen → Apparaten & diensten → *Integratie toevoegen* → **Boodschappen**.
   Is de [Grocy-integratie](https://github.com/custom-components/grocy) al ingesteld, dan wordt die verbinding hergebruikt; anders vul je Grocy-URL en API-sleutel in.

De pagina's staan daarna in de zijbalk als **Boodschappen** (`/boodschappen`), **Eten** (`/eten`) en **Klusjes** (`/klusjes`).

## Grocy voorbereiden

- Geef producten een **standaardwinkel** met dezelfde naam als de boodschappenlijst (bijv. winkel *Lidl* ↔ lijst *Lidl*).
- Gebruik **productgroepen** met een volgnummer voor de looproute, bijv. `01 Groente & fruit`, `02 Brood`.
- Optioneel: maak een gebruikersveld `wekelijks` (geheel getal) op producten voor vaste wekelijkse aankopen.

## Bonnetjes verwerken

De actie verwacht de regels van een bon, bijvoorbeeld uitgelezen door een AI-taak:

```yaml
action: boodschappen.bon_verwerken
data:
  winkel: Lidl
  datum: "2026-10-03"
  bestand: /media/bonnetjes/lidl/bon.jpg   # voorkomt dubbel verwerken
  regels:
    - bon: "SCHARRELEIEREN 6ST"
      product: "Eieren"
      grocy: "Eieren"      # optioneel: exacte Grocy-productnaam
      aantal: 2
      totaal: 3.78
```

## Op een dashboard

Voeg de resource `/boodschappen_static/card.js` (type *JavaScript module*) toe; daarna zijn er twee kaarten,
handig voor een wandtablet (bijv. in een weergave van het type *paneel*):

```yaml
type: custom:eten-card          # of custom:boodschappen-card
show_header: false              # standaard; true toont de titelbalk
```

## Eten instellen

Open *Eten → ⚙*: personen (dieet, allergieën, wanneer ze mee-eten), per weekdag wie kookt en hoeveel tijd er is,
kookstijl en apparaten, afwisseling, overige afspraken, de agenda en het tijdstip van de maaltijd.

## Ontwikkelen

```bash
pip install homeassistant pytest
pytest tests/
python3 tests/eten_smoke.py   # echte HA-core met Local Calendar en een nep-AI-taak
```

## Licentie

MIT
