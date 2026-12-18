# Home Doctor 0.7.2

- Corregge i falsi positivi “integrazione non caricata / installato ma non usato” subito dopo un riavvio (es. Jarvis API, Jarvis Cards, Meross LAN e Home-Assistant-Matter-Hub segnalati mentre erano in uso).
- I controlli basati sulle config entry vengono eseguiti solo a Home Assistant completamente avviato; al termine dell’avvio viene programmata una nuova scansione dopo 60 secondi.
