type Message = {
  role: "user" | "assistant";
  content: string;
  timestamp: number;
};

type Props = {
  message: Message;
};

function formatTime(ts: number) {
  return new Date(ts).toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function ChatMessage({ message }: Props) {
  const isUser = message.role === "user";

  return (
    <div className={`chat-row ${isUser ? "user" : "assistant"}`}>
      {/* avatar */}
      <div className="avatar">{isUser ? "🧑" : "🤖"}</div>

      {/* bubble */}
      <div className="bubble-wrapper">
        <div className={`bubble ${message.role}`}>
          {message.content}
        </div>

        <div className="timestamp">
          {formatTime(message.timestamp)}
        </div>
      </div>
    </div>
  );
}