# Home Doctor v0.6.1

- Niente più falso positivo su `conversation.home_assistant`: i domini conversation/tts/stt/person sono unknown finché Assist non viene usato, ora esclusi dal controllo unknown/unavailable.
- Integrazioni scoperte e ignorate dall'utente (source=ignore: Home Connect ufficiale, MQTT, stampante IPP, SmartThings) non più segnalate come inutilizzate. Browser Mod e Google Assistant SDK Custom esclusi: sono servizi senza entità proprie.
