# **Teknisk specifikation och systemdesign för en lokal MCP-server för Google Tasks**

Den snabba utvecklingen av stora språkmodeller har skapat ett akut behov av standardiserade gränssnitt som tillåter dessa modeller att interagera med externa datakällor och verktyg på ett säkert och effektivt sätt. Model Context Protocol (MCP) har framträtt som den ledande standarden för att lösa detta problem genom att tillhandahålla ett enhetligt protokoll för kontextutbyte.1 Denna rapport redogör för en fullständig teknisk specifikation och applikationsbeskrivning för en lokal MCP-server dedikerad till Google Tasks API. Systemet är utformat för att ge AI-agenter fullständig tillgång till användarens uppgifter och uppgiftslistor, vilket möjliggör avancerad planering, organisering och exekvering av arbetsflöden direkt via språkmodellen.3

## **Arkitektonisk översikt av Model Context Protocol**

Model Context Protocol representerar ett paradigmskifte i hur AI-applikationer byggs. Istället för att varje integration skrivs unikt för varje specifik språkmodell eller plattform, skapar MCP ett abstraktionslager som gör verktyg och data portabla mellan olika värdsystem som Claude Desktop, IDE-tillägg och anpassade AI-agenter.1 Arkitekturen för en lokal Google Tasks MCP-server bygger på en klient-server-modell där servern exekveras i användarens lokala miljö, vilket säkerställer att känsliga data och autentiseringsnycklar förblir under användarens direkta kontroll.6

Valet av transportmekanism är avgörande för systemets prestanda och säkerhet. För lokala installationer används primärt STDIO (Standard Input/Output) som transportprotokoll.6 I detta scenario startar MCP-klienten servern som en underprocess och kommunicerar via JSON-RPC-meddelanden som skickas över standardströmmarna.5 Detta eliminerar behovet av att exponera nätverksportar lokalt och förenklar brandväggskonfigurationer, samtidigt som det ger den lägsta möjliga latensen för verktygsanrop.6 För mer distribuerade miljöer stöder MCP även HTTP med Server-Sent Events (SSE), men för en dedikerad Google Tasks-integration på en lokal maskin är STDIO den rekommenderade standarden på grund av dess enkelhet och robusthet.5

Genom att använda FastMCP-ramverket i Python kan utvecklare snabbt definiera de tre grundpelarna i MCP: verktyg (tools), resurser (resources) och prompter (prompts).2 Verktygen representerar de exekverbara funktionerna i Google Tasks API, såsom att skapa eller flytta en uppgift.3 Resurserna tillhandahåller statisk eller dynamisk data som modellen kan läsa in som kontext, exempelvis en fullständig lista över aktuella projekt.9 Prompterna fungerar som fördefinierade mallar som guidar modellen i hur den bäst interagerar med uppgifterna, till exempel genom att erbjuda en "morgonplanerings-prompt" som automatiskt sammanställer dagens viktigaste prioriteringar.7

## **Detaljerad genomgång av Google Tasks API:ets resurser**

För att en MCP-server ska anses vara fullständig måste den implementera stöd för samtliga delar av Google Tasks API.3 API:et är strukturerat kring två huvudsakliga resurstyper: TaskLists och Tasks.3 Förståelse för dessa resursers interna struktur och begränsningar är avgörande för att bygga en stabil integration.

### **Resursen TaskList**

En uppgiftslista fungerar som en container för enskilda uppgifter. Varje användare har som standard en huvudlista, men kan skapa upp till 2000 ytterligare listor för att organisera olika aspekter av sitt liv eller arbete.11 En TaskList är en relativt enkel resurs men bär på viktig metadata för synkronisering och identifiering.10

| Fält | Typ | Beskrivning och teknisk relevans |
| :---- | :---- | :---- |
| kind | string | Fastställt till "tasks\#taskList". Används för typidentifiering i JSON-svar.10 |
| id | string | Unik identifierare för listan. Detta ID krävs för alla operationer på de uppgifter som ingår i listan.10 |
| etag | string | HTTP ETag som används för optimistisk låsning, vilket förhindrar att uppdateringar skriver över varandra.10 |
| title | string | Listans namn. Kan vara upp till 1024 tecken långt och är det primära fältet som användaren interagerar med.10 |
| updated | string | Senaste ändringstidpunkt formaterad enligt RFC 3339\. Kritisk för att avgöra om lokal data är aktuell.10 |
| selfLink | string | Den fullständiga URL:en till resursen, användbar för direkta API-anrop utanför MCP-kontexten.10 |

### **Resursen Task**

Uppgiften är den centrala enheten i systemet. Google Tasks stöder en hierarkisk struktur där uppgifter kan ha subtasks, vilket skapar en trädstruktur av arbete.4 Denna hierarki uttrycks genom fälten parent och position.4

| Fält | Typ | Detaljerad specifikation |
| :---- | :---- | :---- |
| id | string | Unik identifierare för uppgiften.4 |
| title | string | Uppgiftens rubrik. Max 1024 tecken.4 |
| notes | string | Fördjupad beskrivning eller anteckningar. Max 8192 tecken.4 |
| status | string | Antingen "needsAction" eller "completed". Statusen styr synligheten i många klienter.4 |
| due | string | Förfallodatum i RFC 3339-format. Notera att Google Tasks endast lagrar datum, inte tid, för förfallo.4 |
| completed | string | Tidpunkt då uppgiften markerades som slutförd. Endast läsbart fält.4 |
| parent | string | ID för föräldrauppgiften. Om tomt ligger uppgiften på toppnivå.4 |
| position | string | En sträng som definierar den absoluta ordningen bland syskonuppgifter.4 |
| links | object | En samling länkar till relaterade resurser, såsom Gmail-meddelanden eller Drive-dokument.4 |
| assignmentInfo | object | Innehåller information om uppgiften tilldelats från Google Docs eller Chat Spaces.4 |

Det är viktigt att notera att vissa fält är "Output only", vilket innebär att de genereras av servern och inte kan sättas vid skapande av en uppgift.4 Ett exempel på detta är updated och position. För att ändra en uppgifts position i listan eller dess hierarkiska tillhörighet måste den specifika move-metoden användas istället för en vanlig update eller patch.14

## **Fullständig implementation av API-metoder**

För att uppfylla kravet på att kunna använda "hela Google Task API" måste MCP-servern exponera verktyg som mappar mot samtliga tillgängliga slutpunkter.3 Varje verktyg behöver definieras med tydliga parametrar och typbeskrivningar så att språkmodellen förstår hur den ska generera anropen.8

### **Hantering av uppgiftslistor (Tasklists)**

Operationerna för uppgiftslistor tillåter organisering på hög nivå. LLM:en kan använda dessa för att skapa dedikerade listor för specifika projekt som den hanterar åt användaren.11

1. **list**: Returnerar alla användarens uppgiftslistor. Detta är oftast det första anropet en agent gör för att förstå den övergripande strukturen.3 Metoden stöder pagination via maxResults och pageToken.12  
2. **get**: Hämtar detaljerad information om en specifik lista. Användbart om agenten behöver kontrollera en ETag eller senaste uppdateringstidpunkt för en specifik resurs.10  
3. **insert**: Skapar en ny uppgiftslista. Agenten kan använda detta för att proaktivt föreslå nya kategorier för användarens arbete.3  
4. **update**: Ersätter en hel uppgiftslista. Kräver att alla fält skickas med.3  
5. **patch**: Utför en partiell uppdatering. Detta är oftast den föredragna metoden för AI-agenter eftersom den tillåter ändring av exempelvis endast titeln utan att riskera att skriva över annan metadata.3  
6. **delete**: Tar bort en uppgiftslista. Detta är en destruktiv handling som även raderar alla uppgifter i listan, och servern bör implementera skyddsmekanismer eller tydliga varningar för detta.3

### **Hantering av uppgifter (Tasks)**

Verktygen för enskilda uppgifter utgör kärnan i interaktionen. Här krävs stöd för avancerad filtrering och hierarkisk manipulation.15

1. **list**: Hämtar uppgifter från en specifik lista. Detta verktyg är extremt kraftfullt tack vare dess många filterparametrar.17 Genom att sätta showCompleted till falskt kan agenten fokusera på vad som faktiskt behöver göras, medan dueMin och dueMax tillåter tidsbaserad planering.17  
2. **insert**: Skapar en ny uppgift. Här kan agenten sätta titel, anteckningar, förfallodatum och även placera uppgiften direkt i en hierarki genom att ange parent och previous.15 En viktig teknisk begränsning är att uppgifter som tilldelats från Google Docs inte kan skapas via detta API; de kan endast läsas och modifieras.15  
3. **get**: Returnerar en enskild uppgift. Detta inkluderar all metadata som länkade resurser och tilldelningsinfo.4  
4. **update/patch**: Modifierar en befintlig uppgift. Precis som med listor är patch ofta säkrare för AI-genererade anrop.3  
5. **delete**: Raderar en uppgift. Om uppgiften är en del av en tilldelning (t.ex. från Chat Spaces), raderas även källan i det systemet.4  
6. **clear**: Detta är en specialmetod som markerar alla slutförda uppgifter i en lista som dolda. De raderas inte permanent men försvinner från standardvyn i de flesta klienter.3  
7. **move**: Flyttar en uppgift inom en lista eller till en annan lista.14 Detta är tekniskt komplext då det involverar att ändra uppgiftens relation till dess föräldrar och syskon. Metoden stöder parametrarna parent (för att ändra nivå i hierarkin), previous (för att ändra ordning bland syskon) och destinationTasklist (för att flytta mellan listor).14

## **Avancerad hierarkisk logik och ordningshantering**

En central utmaning i Google Tasks API är hur ordningen på uppgifter hanteras. Till skillnad från många andra system som använder enkla heltal för prioritering, använder Google en "position"-sträng som möjliggör effektiv sortering av tusentals element utan att behöva uppdatera alla vid en förflyttning.4 För en MCP-server innebär detta att verktyget move måste implementeras med precision.14

När en språkmodell vill "prioritera upp en uppgift", räcker det inte med att ändra ett fält. Den lokala servern måste använda tasks.move-anropet. Om agenten vill flytta uppgift A till att bli den första uppgiften under uppgift B, skickas parent=B och previous=None.14 Om den ska ligga efter uppgift C under samma förälder, skickas parent=B och previous=C.14 Det finns strikta regler för dessa operationer: exempelvis kan tilldelade uppgifter (från Docs/Chat) eller återkommande uppgifter inte ha subtasks, och de kan inte själva göras till subtasks.14 Servern måste kunna validera dessa regler och returnera informativa felmeddelanden om modellen försöker utföra en ogiltig handling.20

Hierarkin stöder upp till 2000 subtasks per uppgift.15 För en AI-agent innebär detta en enorm potential för att bryta ner komplexa mål i hanterbara steg. En agent kan instrueras att vid skapande av ett nytt projekt (en TaskList) automatiskt generera en struktur av milstolpar (Tasks) och detaljerade underaktiviteter (Subtasks), vilket utnyttjar API:ets fulla kapacitet för strukturerad data.4

## **Autentisering: OAuth 2.0 och PKCE för lokala servrar**

Eftersom MCP-servern för Google Tasks hanterar privat användardata, är säkerhetsarkitekturen kring autentisering och auktorisering av högsta prioritet.22 Google kräver användning av OAuth 2.0, och för en lokal desktop-applikation som en MCP-server är standarden "Installed App Flow" med Proof Key for Code Exchange (PKCE) den föreskrivna metoden.24

### **Implementationssteg för autentisering**

Först måste utvecklaren registrera en klient i Google Cloud Console.22 Det är viktigt att välja rätt klienttyp, i detta fall "Desktop app" eller "iOS/Android" beroende på plattform, men för en Python-baserad lokal server är det Desktop-profilen som gäller.22 I konsolen aktiveras Google Tasks API och de nödvändiga rättigheterna (scopes) definieras, primärt https://www.googleapis.com/auth/tasks.26

Själva flödet fungerar enligt följande:

1. **Kodverifiering**: Servern genererar en code\_verifier (en kryptografisk slumpmässig sträng) och en code\_challenge som är en hash av verifieraren.24  
2. **Auktoriseringsbegäran**: Servern skickar användaren till Googles inloggningssida med utmaningen som parameter. Användaren ger sitt samtycke till applikationen.22  
3. **Hantering av svar**: Efter godkännande omdirigeras användaren tillbaka (ofta till en lokal port som servern lyssnar på, t.ex. http://localhost:8080) med en auktoriseringskod.24  
4. **Token-utbyte**: Servern skickar koden tillsammans med den ursprungliga code\_verifier till Googles tokenslutpunkt. Google verifierar att anropet kommer från samma applikation som initierade flödet och utfärdar en access\_token och en refresh\_token.23

### **Säker lagring och Token Rotation**

En access\_token är kortlivad, vanligtvis giltig i en timme.28 För att servern ska kunna fungera sömlöst i bakgrunden utan att användaren behöver logga in vid varje start, måste refresh\_token lagras säkert.28 I en lokal miljö bör servern undvika att lagra tokens i klartextfiler.28 Istället rekommenderas användning av plattformsspecifika säkra lagringar som Windows Credential Manager eller macOS Keychain.28

Token-rotation är en annan kritisk säkerhetsfunktion.29 Varje gång en refresh\_token används för att hämta en ny access\_token, utfärdar Google även en ny refresh\_token och ogiltigförklarar den gamla.29 Detta skapar en säker kedja av tokens och minskar risken drastiskt om en token skulle läcka.29 MCP-servern måste implementera logik för att hantera detta utbyte och uppdatera sin lokala säkra lagring vid varje lyckad rotation.29

## **Systemdesign med FastMCP och Python**

FastMCP är ett ramverk byggt ovanpå det officiella MCP Python SDK:et, designat för att minimera boilerplate och maximera produktiviteten för utvecklare.2 Genom att använda Python-dekoratorer kan vi mappa Google Tasks API-funktioner till MCP-verktyg på ett sätt som känns naturligt för språket.2

### **Strukturell uppbyggnad av servern**

Servern initieras genom att skapa en instans av FastMCP.6 Varje API-metod från Google Tasks mappas sedan till en asynkron Python-funktion. Användningen av asynkrona funktioner (async def) är viktig eftersom MCP-klienter ofta gör flera samtidiga anrop, exempelvis för att hämta resurser samtidigt som ett verktyg exekveras.6 FastMCP hanterar detta genom en intern händelseloop som säkerställer att servern förblir responsiv.6

| Komponent | Funktion i Google Tasks MCP-server |
| :---- | :---- |
| **Pydantic Modeller** | Används för att definiera strikta scheman för Tasks och TaskLists. Detta säkerställer att LLM:en skickar korrekt formaterad data innan ett API-anrop ens initieras.8 |
| **Context Logging** | Genom att använda ctx.log() kan servern skicka debug-information tillbaka till klienten (t.ex. Claude Desktop) utan att störa STDIO-protokollet.31 |
| **Error Transforms** | Omvandlar Google API:ets felkoder (som 403 eller 429\) till mänskligt läsbara instruktioner för språkmodellen, så att den kan förstå varför en handling misslyckades.20 |
| **Rate Limiting** | Implementerar lokal "throttling" för att respektera Googles kvoter och undvika att applikationen blir blockerad.20 |

### **Implementation av verktyg via dekoratorer**

När en funktion dekoreras med @mcp.tool(), inspekterar FastMCP automatiskt funktionens signatur och typanteckningar för att generera ett JSON-schema.8 Detta schema skickas till språkmodellen så att den vet exakt vilka parametrar som krävs.8 Till exempel, för create\_task, kan vi definiera parametrar som title: str, notes: Optional\[str\], och due\_date: Optional\[datetime\].8 FastMCP hanterar konverteringen mellan Python-typer och MCP-protokollets JSON-typer sömlöst.8

## **Felhantering, Kvoter och API-begränsningar**

Ett robust system måste kunna hantera de oundvikliga fel som uppstår vid interaktion med ett molnbaserat API.20 Google Tasks API har specifika kvoter och begränsningar som en MCP-server måste navigera för att ge en bra användarupplevelse.21

### **Hantering av Quota och Rate Limits**

Google tillämpar flera typer av gränser: dagliga kvoter för projektet, per-användare-gränser och hastighetsbegränsningar för samtidiga anrop.20 Om en AI-agent börjar skicka hundratals anrop i snabb följd (vilket kan hända om den hamnar i en loop), kommer API:et att returnera en 403 User Rate Limit Exceeded eller 429 Too Many Requests.20

Den tekniska specifikationen för servern inkluderar därför en "Exponential Backoff"-algoritm.20 Vid ett hastighetsrelaterat fel bör servern inte omedelbart ge upp och rapportera ett fel till användaren. Istället bör den vänta en kort tid, som ökar exponentiellt vid upprepade fel, innan den försöker igen.20 Detta är en standardpraxis för Google Cloud-tjänster och säkerställer maximal tillgänglighet även under perioder av hög belastning.20

### **Tolkning av felkoder för LLM-kontext**

En unik aspekt av MCP-servrar är att mottagaren av ett felmeddelande ofta är en språkmodell, inte en människa. Därför bör servern transformera tekniska fel till semantiska instruktioner.1

| HTTP Kod | Tekniskt fel | Semantisk transformation för AI |
| :---- | :---- | :---- |
| 400 | Bad Request | "Parametern 'due' är felaktigt formaterad. Använd RFC 3339-format, t.ex. '2025-04-10T12:00:00Z'." 21 |
| 401 | Unauthorized | "Sessionen har löpt ut. Jag behöver initiera en ny autentisering." 20 |
| 403 | Forbidden | "Denna handling är inte tillåten. Det kan bero på att uppgiften är skrivskyddad eller att en kvot har nåtts." 20 |
| 404 | Not Found | "Uppgiften eller listan du försöker nå finns inte längre. Kontrollera ID:t." 20 |

Genom att ge modellen denna typ av specifik feedback kan den ofta korrigera sitt eget beteende (t.ex. genom att formatera om ett datum) utan att användaren behöver ingripa.1

## **Resurshantering och dynamisk kontext**

Förutom de aktiva verktygen kan en MCP-server exponera "Resources" som låter AI:n läsa in stora mängder data på ett strukturerat sätt.1 För Google Tasks kan detta innebära att man exponerar hela uppgiftslistor som dynamiska resurser via URI-mönster som tasks://{list\_id}/full\_view.7

När en agent begär en resurs, exekverar servern nödvändiga API-anrop och sammanställer resultatet till ett format som är optimerat för modellens kontextfönster.1 Istället för att bara returnera rå JSON, kan servern formatera informationen som en läsbar Markdown-tabell eller en hierarkisk punktlista, vilket ofta ger bättre resultat vid resonemang.1 FastMCP stöder även "Resource Templates", vilket gör det möjligt att definiera mönster för resurser som genereras on-the-fly baserat på användarens aktuella behov.9

## **Deployment och lokal integration**

Slutligen måste MCP-servern kunna installeras och köras enkelt i användarens miljö. Den rekommenderade metoden är att paketera servern som en Python-applikation som kan hanteras via uv eller pip.2

### **Konfiguration för Claude Desktop**

Claude Desktop är för närvarande den primära värden för MCP-servrar. För att integrera Google Tasks-servern läggs en konfiguration till i filen claude\_desktop\_config.json.5 Denna fil instruerar Claude om hur servern ska startas och vilka miljövariabler som ska skickas med, såsom GOOGLE\_CLIENT\_ID och GOOGLE\_CLIENT\_SECRET.5

Exempel på konfigurationsblock:

JSON

"mcpServers": {  
  "google-tasks-local": {  
    "command": "uv",  
    "args": \[  
      "run",  
      "--with", "fastmcp",  
      "--with", "google-api-python-client",  
      "path/to/your/server.py"  
    \],  
    "env": {  
      "GOOGLE\_CLIENT\_ID": "din\_id",  
      "GOOGLE\_CLIENT\_SECRET": "din\_hemlighet",  
      "TOKEN\_STORAGE\_PATH": "\~/.config/mcp-google-tasks/tokens.json"  
    }  
  }  
}

Denna setup tillåter Claude att automatiskt starta servern i bakgrunden vid uppstart.6 Eftersom transporten sker via STDIO, finns det inga externa beroenden eller nätverkskonfigurationer som användaren behöver hantera efter den initiala OAuth-inloggningen.6

## **Slutsats och framtidsutsikter**

Implementeringen av en fullständig MCP-server för Google Tasks enligt denna specifikation ger användare en oöverträffad nivå av kontroll och automatisering över sin personliga produktivitet.1 Genom att kombinera kraften i Google Tasks API med den standardiserade flexibiliteten i Model Context Protocol, skapas en brygga mellan statiska data och intelligent handling.2

Systemet är inte bara en teknisk lösning för att hantera listor, det är en grundpelare i det framväxande ekosystemet av AI-agenter.1 Framtida expansioner av denna server skulle kunna inkludera integrationer med Google Calendar för att skapa en enhetlig vy av tid och uppgifter, eller användning av avancerad prompt engineering för att låta agenten agera som en proaktiv projektledare.13 Genom att strikt följa specifikationerna för OAuth 2.0, PKCE och Google Tasks hierarkiska modeller, säkerställs att lösningen är både säker, skalbar och redo för den framtid där AI är en integrerad del av vår dagliga digitala vardag.14