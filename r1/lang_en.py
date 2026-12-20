"""English texts (default language). The keys are the Portuguese strings used in the code."""
EN = {
    # --- button names
    "Botão esquerdo": "Left button", "Botão direito": "Right button", "Botão da roda (clique)": "Wheel button (click)",
    "Lateral de cima": "Upper side button", "Lateral de baixo": "Lower side button", "Botão sob a roda": "Button below the wheel",
    "economia de energia": "power saving", "rápido": "fast",
    # --- actions
    "Desativado": "Disabled", "Clique esquerdo": "Left click", "Clique direito": "Right click", "Botão do meio": "Middle button",
    "Voltar": "Back", "Avançar": "Forward", "Clique duplo": "Double click", "Botão de disparo": "Fire button",
    "Rolar para cima": "Scroll up", "Rolar para baixo": "Scroll down", "Rolar para a esquerda": "Scroll left",
    "Rolar para a direita": "Scroll right",
    "DPI: alternar estágio": "DPI: cycle stage", "DPI: aumentar": "DPI: increase", "DPI: diminuir": "DPI: decrease",
    "Mídia: abrir player": "Media: open player", "Mídia: faixa anterior": "Media: previous track",
    "Mídia: próxima faixa": "Media: next track", "Mídia: tocar/pausar": "Media: play/pause", "Mídia: parar": "Media: stop",
    "Mídia: mudo": "Media: mute", "Mídia: volume +": "Media: volume +", "Mídia: volume −": "Media: volume −",
    "Navegador: página inicial": "Browser: home", "Navegador: pesquisar": "Browser: search",
    "Navegador: voltar página": "Browser: back", "Navegador: parar carregamento": "Browser: stop loading",
    "Navegador: atualizar": "Browser: refresh", "Navegador: avançar página": "Browser: forward",
    "Easy Aim (tecla de mira)": "Easy Aim (sniper key)", "Abrir e-mail": "Open email",
    "Abrir calculadora": "Open calculator", "Abrir Meu Computador": "Open My Computer",
    "Atalho de teclado…": "Keyboard shortcut…", "Macro…": "Macro…", "Atalho: ": "Shortcut: ", "Macro: ": "Macro: ",
    "gravado no mouse": "stored on the mouse",
    # --- time
    "30 segundos": "30 seconds", "{} min": "{} min",
    # --- macro modes
    "Repetir N vezes": "Repeat N times", "Repetir até apertar qualquer tecla": "Repeat until any key is pressed",
    "Repetir enquanto segurar o botão": "Repeat while the button is held",
    # --- menu / header
    "Idioma": "Language", "Sobre": "About", "Menu": "Menu",
    "Botões": "Buttons", "Macros": "Macros", "Ajustes": "Settings", "Energia": "Power", "Perfis": "Profiles",
    "Configurador para Linux": "Configurator for Linux",
    "Clique num número para configurar o botão": "Click a number to configure that button",
    # --- buttons page
    "Função de cada botão": "Button functions",
    "Os botões 1 a 3 são fixos (o app oficial também os trava). Os botões 4, 5 e 6 podem ser trocados.":
        "Buttons 1 to 3 are fixed (the official app locks them too). Buttons 4, 5 and 6 can be changed.",
    "Atalhos, macros (teclas e cliques) e as ações da lista foram testados no mouse real. O botão de disparo age como um clique esquerdo enquanto você segura.":
        "Shortcuts, macros (keys and clicks) and the listed actions were tested on a real mouse. The fire button acts as a left click while you hold it.",
    # --- macros page
    "Seus macros": "Your macros",
    "Grave uma sequência de teclas com os atrasos reais e atribua a um botão (aba Botões).":
        "Record a key sequence with its real delays and assign it to a button (Buttons tab).",
    "Novo macro…": "New macro…",
    "Cada botão guarda um macro de até 48 eventos (tecla apertada ou solta). Os atrasos vão em passos de 10 ms (10 a 1270 ms). Use “Inserir clique” para pôr cliques do mouse no macro.":
        "Each button stores a macro of up to 48 events (key down or up). Delays go in 10 ms steps (10 to 1270 ms). Use “Insert click” to add mouse clicks to the macro.",
    "Nenhum macro ainda": "No macros yet", "Clique em “Novo macro…” e grave suas teclas.": "Click “New macro…” and record your keys.",
    "{} eventos: {}{}": "{} events: {}{}", "Editar": "Edit", "Excluir": "Delete", "Macro {}": "Macro {}",
    "Editar macro": "Edit macro", "Novo macro": "New macro", "Nome": "Name", "Reprodução": "Playback", "Repetições": "Repetitions",
    "●  Gravar teclas": "●  Record keys", "■  Parar gravação": "■  Stop recording",
    "Clique em Gravar e digite. O tempo entre as teclas é gravado.": "Click Record and type. The time between keys is recorded.",
    "Inserir clique:": "Insert click:", "Esq.": "Left", "Dir.": "Right", "Meio": "Middle",
    "(nenhum evento)": "(no events)", "apertar": "press", "soltar": "release",
    "Apagar último": "Delete last", "Limpar": "Clear", "Salvar macro": "Save macro",
    "Grave ao menos uma tecla": "Record at least one key",
    "Atalho para o botão {}": "Shortcut for button {}", "Macro para o botão {}": "Macro for button {}",
    "Pressione a combinação de teclas…": "Press the key combination…",
    "Ex.: Ctrl+C, Alt+Tab, F5. Teclas isoladas também valem.": "E.g. Ctrl+C, Alt+Tab, F5. Single keys work too.",
    "O botão vai digitar essa combinação quando pressionado.": "The button will type this combination when pressed.",
    "Tecla não suportada — tente outra": "Unsupported key — try another one",
    "Cancelar": "Cancel", "Aplicar": "Apply", "Salvar": "Save",
    "Crie um macro primeiro, na aba Macros": "Create a macro first, in the Macros tab",
    "Escolha o macro que será gravado no mouse.": "Choose the macro to store on the mouse.",
    "Gravar no mouse": "Write to mouse",
    # --- DPI / settings
    "Estágios de DPI": "DPI stages",
    "O botão de rádio marca o estágio ativo. Acima de ~10.800 a sensibilidade anda em passos de 85.":
        "The radio button marks the active stage. Above ~10,800 the sensitivity moves in steps of 85.",
    "Estágio {}": "Stage {}", "Usar este estágio agora": "Use this stage now",
    "Taxa": "Rate", "Taxa de relatório (polling)": "Report rate (polling)",
    "Quantas vezes por segundo o mouse informa a posição": "How many times per second the mouse reports its position",
    "Sensor e botões": "Sensor and buttons", "Tempo de resposta dos botões": "Button response time",
    "Debounce em milissegundos — menor é mais rápido, maior evita duplo-clique indesejado":
        "Debounce in milliseconds — lower is faster, higher avoids unwanted double clicks",
    "Controle de ondulação (Ripple)": "Ripple control", "Suaviza o movimento em DPI alto": "Smooths movement at high DPI",
    "Alinhamento de ângulo (Angle Snap)": "Angle snapping", "Endireita linhas retas — ruim para jogos": "Straightens lines — bad for gaming",
    # --- power
    "Economia de energia": "Power saving",
    "Quanto tempo parado até o mouse dormir. Depois de dormir, é preciso mexer nele para voltar.":
        "How long the mouse stays idle before sleeping. After it sleeps, you need to move it to wake it.",
    "Suspensão": "Sleep", "Tempo parado até entrar em suspensão (minutos)": "Idle time before sleep (minutes)",
    "Suspensão profunda": "Deep sleep", "Tempo até desligar quase tudo para poupar a bateria (minutos)":
        "Time until almost everything is turned off to save battery (minutes)",
    "Bateria": "Battery", "Bateria: {}%": "Battery: {}%", "  ⚡ carregando": "  ⚡ charging", "⚡ carregando": "⚡ charging", " — carregando": " — charging",
    "Carregando pelo cabo": "Charging via cable", "Usando a bateria": "Running on battery",
    "Aguardando o mouse informar…": "Waiting for the mouse to report…",
    "O receptor envia o nível sozinho, a cada poucos segundos.": "The receiver sends the level by itself every few seconds.",
    # --- profiles
    "Perfis salvos neste computador": "Profiles saved on this computer",
    "O mouse não guarda perfis; eles ficam em ~/.config/attack-shark-r1.": "The mouse does not store profiles; they live in ~/.config/attack-shark-r1.",
    "Salvar configuração atual…": "Save current settings…", "Importar arquivo…": "Import file…",
    "Nenhum perfil salvo ainda": "No saved profiles yet",
    "Ajuste o mouse e use “Salvar configuração atual”.": "Adjust the mouse and use “Save current settings”.",
    "Nome do perfil (ex.: FPS, Trabalho)": "Profile name (e.g. FPS, Work)", "Salvar perfil": "Save profile",
    "Guarda DPI, polling, energia e botões atuais.": "Stores the current DPI, polling, power and buttons.",
    "Perfil salvo": "Profile saved", "Perfil “{}” aplicado": "Profile “{}” applied", "Perfil “{}” importado": "Profile “{}” imported",
    "Exportar": "Export", "Exportar perfil": "Export profile", "Perfil exportado": "Profile exported",
    "Importar perfil": "Import profile", "Arquivo de perfil inválido": "Invalid profile file",
    # --- status
    "● Conectado": "● Connected", "● Conectado pelo cabo": "● Connected by cable",
    "● Cabo — aguardando o mouse": "● Cable — waiting for the mouse", "● Mouse dormindo — mexa nele": "● Mouse asleep — move it",
    "● Receptor não encontrado": "● Receiver not found", "● Sem permissão de acesso": "● No access permission",
    "O sistema não deixou o app acessar o mouse. Instale a regra de acesso (udev) e reconecte o receptor.":
        "The system did not let the app access the mouse. Install the access rule (udev) and reconnect the receiver.",
    "Como instalar": "How to install",
    "Receptor 2.4G do R1 não encontrado. Conecte o receptor USB e ligue o mouse.":
        "R1 2.4G receiver not found. Plug in the USB receiver and turn the mouse on.",
    "Mouse no cabo: aguardando resposta dele. Se não responder, desplugue e use o modo receptor.":
        "Mouse on cable: waiting for it to answer. If it does not, unplug the cable and use receiver mode.",
    "O mouse está dormindo. Mova-o ou clique para acordá-lo e poder mudar as configurações.":
        "The mouse is asleep. Move or click it to wake it and change the settings.",
    "Carregar": "Load",
    "Grava este perfil no mouse": "Writes this profile to the mouse",
    "Regra de acesso ao mouse": "Mouse access rule",
    "Rode no terminal, dentro da pasta onde você baixou o repositório:\n\n    ./install.sh\n\nEle pede sua senha uma vez para copiar a regra udev. Depois desconecte e reconecte o receptor USB.":
        "Run this in a terminal, inside the folder where you cloned the repository:\n\n    ./install.sh\n\nIt asks for your password once to copy the udev rule. Then unplug and replug the USB receiver.",
    "Entendi": "Got it",
    # --- language / about
    "Reiniciar para aplicar o idioma": "Restart to apply the language",
    "O app precisa reabrir para trocar o idioma. Suas configurações no mouse não mudam.":
        "The app needs to reopen to change the language. Your mouse settings do not change.",
    "Depois": "Later", "Reiniciar agora": "Restart now",
    "Configurador não oficial para o mouse Attack Shark R1 no Linux, feito por engenharia reversa do protocolo.":
        "Unofficial configurator for the Attack Shark R1 mouse on Linux, built by reverse engineering the protocol.",
    "Projeto da comunidade": "Community project",
    # --- keys.py / device.py
    "Espaço": "Space", "Clique esq.": "Left click", "Clique dir.": "Right click", "Clique meio": "Middle click",
    "Alterações aplicadas no mouse": "Changes applied to the mouse",
    "Mouse dormindo — mexa nele para aplicar": "Mouse asleep — move it to apply",
    "Não consegui confirmar a gravação — tentando de novo": "Could not confirm the write — trying again",
    "Sem leitura da bateria": "No battery reading",
    "● Bluetooth (sem configuração)": "● Bluetooth (no configuration)",
    "O mouse está em modo Bluetooth. As configurações só podem ser lidas e alteradas pelo receptor 2.4G ou pelo cabo USB: troque o modo do mouse ou plugue o cabo.": "The mouse is in Bluetooth mode. Settings can only be read and changed through the 2.4G receiver or the USB cable: switch the mouse mode or plug in the cable.",
    "● Conectado por Bluetooth": "● Connected via Bluetooth",
    "Bluetooth: dá para ver e gravar DPI, botões e tempos. Macros e taxa de polling só pelo receptor 2.4G ou pelo cabo.": "Bluetooth: you can view and save DPI, buttons and timings. Macros and polling rate only through the 2.4G receiver or the cable.",
    "Por Bluetooth não dá para gravar macros nem a taxa de polling: use o receptor 2.4G ou o cabo para isso": "Macros and the polling rate cannot be saved over Bluetooth: use the 2.4G receiver or the cable for those",
}
