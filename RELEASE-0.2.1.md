## Home Doctor 0.2.1 — pulsante menu su mobile

### Correzioni

- **Pannello su mobile**: in modalità narrow (app mobile) ora compare
  in alto a sinistra il pulsante menu standard di Home Assistant
  (`ha-menu-button`) per riaprire la barra laterale e cambiare
  schermata. Prima, dal pannello Home Doctor non c'era modo di
  tornare alla barra laterale.
- Se `ha-menu-button` non è ancora definito al caricamento del
  pannello, viene mostrato un pulsante di riserva che invia l'evento
  `hass-toggle-menu`; appena l'elemento standard è disponibile lo
  sostituisce automaticamente.

### Note

- Nessuna modifica a controlli, sensori e configurazione: è solo una
  correzione dell'interfaccia del pannello.
