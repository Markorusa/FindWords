Il lavoro di ricerca di termini all'interno dei log si divide in vari moduli.

1. Conversione del log in formato txt
Occorre avere a disposizione i log in formato txt. Se i log sono in formato PDF si può usare un sistema di OCR per la conversione.

2. Ricerca di termini utili
Facoltativo: è possibile impiegare il programma "findWords_txt_only.py" per eseguire delle analisi preliminari sul log prima di convertirlo in JSON. L'analisi si divide in 5 sezioni e aiuta a localizzare i termini utili per la ricerca all'interno del log.

3. Conversione del log in formato JSON
I programmi "log_to_json_nomeFile.py" (disponibili nelle cartelle "Transcript_nomeFile") si occupano della conversione  pulita di log specifici da formato txt a JSON. È importante sottolineare che ogni log (della collezione "NASA mission transcript collection" almeno) è diverso dagli altri, di conseguenza il singolo programma ha il compito di identificare le porzioni di testo da eliminare e non includerle nelle conversazioni. Bisogna quindi costruire un programma ad hoc in base al log che si sta usando.

4. Ricerca delle emozioni nel log in formato JSON
Il programma "findWords_json_only.py" si occupa di cercare i termini contenuti nelle descrizioni delle emozioni (cartella "genres", vedere il main del programma per cambiare i riferimenti) all'interno dei log in formato JSON. Si passa quindi da un log che per ogni entry contiene solo i campi "time", "speaker" e "text", a un log che per ogni entry contiene informazioni su tutte le emozioni semplici e complesse rilevate. Per la rilevazione di emozioni complesse il programma cerca i termini contenuti nel campo "Result" dell'output della combinazione di emozioni svolta da DEGARI (cartella "prototipi_14_termini"). Il programma conta anche il numero di parole e di stop words in ogni entry. Per calcolare il punteggio attribuito ad ogni emozione in una entry, il programma somma i punteggi di tutti i termini assegnati a quell'emozione; inoltre crea un campo in cui applica una funzione "compute_function_for_basics_and_complex_emotions" per attribuire alle emozioni ritrovate punteggi secondo una scala differente (ad esempio si possono considerare il numero di parole e di stop words di una entry per ottenere un valore delle emozioni assegnate a quella entry).

5. Confronto tra findWords e LLM
Se si prende il log JSON ottenuto al punto 3. e lo si fornisce ad un LLM esterno (che in questo caso specifico adotta la Zero-Shot Classification), si può eseguire un confronto delle emozioni rilevate da findWords e dall'LLM. Assumendo che la classificazione svolta dall'LLM ritorni un file in formato CSV, il programma "confronto_findwords_LLM" si occupa di restituire un nuovo log JSON che comprende i risultati di entrambe le analisi, oltre che un txt che riporta le statistiche relative.