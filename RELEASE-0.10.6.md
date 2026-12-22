# Home Doctor 0.10.6 — design system Habix

- **Design system Habix approvato** applicato a pannello e card:
  base neutra come la Home (sfondo `#101112`, card `#1B1C1E`,
  tile `#232527`, bordo bianco 9%, testo `#F5F5F5`/`#A8ADB3`/
  `#7D838A`), indipendente dal tema di Home Assistant.
- **Gradiente sobrio** petrolio → blu → viola
  (`#1F4E5F → #2F4F74 → #4B3F6E`) solo sul pulsante primario
  «Controllo ora» (e «Mostra tutto» a vuoto); logo brand
  invariato. Niente gradiente su sfondi, card, chip o titoli.
- **Chip e schede attive bianchi** (`#F5F5F5`, testo `#111`),
  contatori bianchi; categoria attiva con bordo petrolio tenue.
  Azioni secondarie neutre su tile, conferma pericolosa rossa
  traslucida.
- **Stati con i colori del sistema**: ok `#34D399`, attenzione
  `#FBBF24` (ambra solo qui), allarme `#F87171`, info `#6FA8BB`
  — punteggio, gravità (badge tondi traslucidi), categorie,
  gauge e grafici. Bordo sinistro di gravità invariato.
- Raggi e campi allineati: card 18, pulsanti 14, chip tondi,
  ricerca `#141516` raggio 12 con focus petrolio tenue.
- Nessun cambio a layout, testi, controlli, servizi, permessi
  admin o logica. Card dashboard con la stessa base neutra.
- Versioni allineate: manifest, `FRONTEND_VERSION`, card e
  pannello (tag `home-doctor-panel-0-10-6`) a 0.10.6.
