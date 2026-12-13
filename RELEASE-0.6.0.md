## Home Doctor v0.6.0

Nuovo controllo **risorse di sistema**: Home Doctor ora sorveglia
anche CPU, RAM, disco e temperatura del sistema che ospita Home
Assistant.

- **Auto-rilevamento**: i sensori dell'integrazione integrata
  **System Monitor** vengono trovati da soli
  (`sensor.processor_use`, `sensor.memory_use_percent`,
  `sensor.disk_use_percent`, `sensor.processor_temperature` e
  varianti con prefisso dispositivo o localizzate, inclusi i nomi
  nuovi senza suffisso `_percent` come «Disk usage (%)»). Basta
  aggiungere System Monitor da Impostazioni → Dispositivi e servizi
  e abilitare i sensori: sono disabilitati di default, per il disco
  serve quello in percentuale («Disk usage (%)»), non i GiB
  usati/liberi, che Home Doctor non scambia mai per una percentuale.
- **Sensori configurabili**: in Configura Home Doctor puoi scegliere
  tu le quattro entità (CPU %, RAM %, disco %, temperatura CPU) se
  usi sensori diversi.
- **Soglie configurabili**: CPU e RAM segnalano solo se restano
  sopra soglia in modo sostenuto (predefinito 90% per 10 minuti, così
  i picchi brevi non disturbano); disco pieno a 85% (gravità media)
  e 95% (alta); temperatura CPU a 80 °C. Isteresi di 5 punti per non
  far lampeggiare il problema intorno alla soglia.
- I problemi di sistema compaiono nella categoria **Sistema** del
  pannello, nelle notifiche dei nuovi problemi e nel report
  settimanale, come tutti gli altri.
- Controllo **disattivabile** da opzioni; senza sensori di sistema
  resta silenzioso (solo una nota informativa nel pannello).

English: new **system resources** check (CPU/RAM/disk/temperature).
Auto-detects the built-in System Monitor sensors, or pick your own
entities under Configure Home Doctor. CPU/RAM flag only when
sustained above threshold (default 90% for 10 minutes); disk 85%
medium / 95% high; CPU temperature 80 °C. Can be disabled; silent
when no system sensors are present.
