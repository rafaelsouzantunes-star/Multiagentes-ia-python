import { ChatHeader } from "./components/ChatHeader";
import { Composer } from "./components/Composer";
import { MessageList } from "./components/MessageList";
import { NameGate } from "./components/NameGate";
import { SpecialistStatus } from "./components/SpecialistStatus";
import { useChat } from "./hooks/useChat";

export default function App() {
  const chat = useChat();
  const { nome, mensagens, pendente } = chat.state;

  return (
    <div className="app">
      <ChatHeader nome={nome} onTrocarNome={chat.trocarNome} onNovaConversa={chat.novaConversa}>
        <SpecialistStatus />
      </ChatHeader>
      {nome ? (
        <main className="chat" aria-label="Chat do atendimento">
          <MessageList
            mensagens={mensagens}
            ocupado={pendente !== null}
            demorando={chat.demorando}
            onTentarNovamente={chat.tentarNovamente}
          />
          <Composer ocupado={pendente !== null} onEnviar={chat.enviar} />
        </main>
      ) : (
        <NameGate onConfirmar={chat.definirNome} />
      )}
    </div>
  );
}
