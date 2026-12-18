# Home Doctor 0.7.0

- **Disinstalla dal pannello**: sulle card "Installato ma non usato
  (Marketplace)" compare il pulsante **Disinstalla** (solo
  amministratori, solo pacchetti Marketplace singoli con repository
  noto dal `release_url` della update entity). Primo click chiede
  conferma inline ("Confermi disinstallazione?"), il secondo chiama
  il nuovo servizio `home_doctor.disinstalla_marketplace`, che
  rivalida problema e permessi lato server, risolve owner/repo
  nell'id installato via `marketplace/repositories/list` e rimuove
  con `marketplace/repository/uninstall`. Duplicati e add-on non
  hanno il pulsante: per i duplicati non è chiaro quale copia
  rimuovere.
- **Apri nel Marketplace**: accanto a Disinstalla, apre quel
  repository nel Marketplace della propria istanza tramite My link
  ufficiale `marketplace_repository` (già filtrato sul pacchetto),
  per chi preferisce rimuovere dalla pagina nativa.
- Gli errori del Marketplace vengono mostrati nel pannello con il
  messaggio vero, non più generico.
