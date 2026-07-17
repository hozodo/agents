import { useEffect, useRef, useState } from "react";
import logo from "./assets/logo.png";

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

function generateId() {
  if (typeof crypto !== "undefined" && crypto.randomUUID) {
    return crypto.randomUUID();
  }

  return `${Date.now()}-${Math.random().toString(36).substring(2, 15)}`;
}

type Message = {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: number;
  streaming?: boolean;
};

function ChatBubble({ msg }: { msg: Message }) {
  return (
    <div
      className={`max-w-[70%] px-4 py-3 rounded-xl text-sm shadow-sm whitespace-pre-wrap ${
        msg.role === "user"
          ? "bg-red-50 text-red-900 border border-red-100"
          : "bg-gray-50 text-gray-800 border border-gray-200"
      }`}
    >
      {msg.role === "assistant" ? (
        <div className="prose prose-sm max-w-none">
          <ReactMarkdown remarkPlugins={[remarkGfm]}>
            {msg.content}
          </ReactMarkdown>

          {msg.streaming && (
            <span className="inline-block ml-1 animate-pulse text-gray-500">
              ▍
            </span>
          )}
        </div>
      ) : (
        msg.content
      )}

      <div className="mt-2 text-[11px] text-gray-500 opacity-80">
        {new Date(msg.timestamp).toLocaleTimeString([], {
          hour: "2-digit",
          minute: "2-digit",
        })}
      </div>
    </div>
  );
}

export default function App() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");

  const chatEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const sendMessage = async () => {
    if (!input.trim()) return;

    const question = input;

    // const userId = crypto.randomUUID();
    // const assistantId = crypto.randomUUID();
    const userId = generateId();
    const assistantId = generateId();

    const userMessage: Message = {
      id: userId,
      role: "user",
      content: question,
      timestamp: Date.now(),
    };

    const assistantMessage: Message = {
      id: assistantId,
      role: "assistant",
      content: "",
      timestamp: Date.now(),
      streaming: true,
    };

    setMessages((prev) => [...prev, userMessage, assistantMessage]);
    setInput("");

    try {
      const response = await fetch("http://127.0.0.1:8000/chat-stream", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ question }),
      });

      if (!response.body) throw new Error("No stream");

      const reader = response.body.getReader();
      const decoder = new TextDecoder();

      let text = "";

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;

        const chunk = decoder.decode(value, { stream: true });
        const lines = chunk.split("\n").filter(Boolean);

        for (const line of lines) {
          const data = JSON.parse(line);

          if (data.token) {
            text += data.token;

            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId
                  ? { ...m, content: text, streaming: true }
                  : m,
              ),
            );
          }

          if (data.done) {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId ? { ...m, streaming: false } : m,
              ),
            );
          }
        }
      }
    } catch (err) {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantId
            ? {
                ...m,
                content: "Unable to connect to backend.",
                streaming: false,
              }
            : m,
        ),
      );
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter") sendMessage();
  };

  return (
    <div className="flex flex-col h-screen bg-gray-100">
      {/* ================= NAVBAR ================= */}
      <header className="relative h-16 bg-white border-b shadow-sm overflow-visible">
        <div className="flex h-full items-center justify-between px-6">
          <div className="relative flex items-center">
            <img
              src={logo}
              alt="Logo"
              className="absolute -top-8 left-0 h-36 w-auto object-contain z-30 drop-shadow-lg"
            />

            <div className="ml-32">
              <h1 className="text-lg font-semibold text-gray-800">
                Revenue Integrity Knowledge Agent
              </h1>
              <p className="text-sm text-gray-500">AI Knowledge Assistant</p>
            </div>
          </div>

          <div className="flex gap-6 text-sm text-gray-600">
            <button className="hover:text-red-600">Home</button>
            <button className="hover:text-red-600">Docs</button>
            <button className="hover:text-red-600">Settings</button>
          </div>
        </div>
      </header>

      {/* ================= CHAT ================= */}
      <main className="flex-1 overflow-auto bg-gray-50">
        <div className="max-w-6xl mx-auto w-full p-6 space-y-4">
          {messages.length === 0 && (
            <div className="flex h-full items-center justify-center text-gray-500">
              Ask something to Revenue Integrity Knowledge Repository
            </div>
          )}

          {messages.map((msg) => (
            <div
              key={msg.id}
              className={`flex ${
                msg.role === "user" ? "justify-end" : "justify-start"
              }`}
            >
              <ChatBubble msg={msg} />
            </div>
          ))}

          <div ref={chatEndRef} />
        </div>
      </main>

      {/* ================= INPUT ================= */}
      <footer className="bg-red-50 border-t border-red-100">
        <div className="max-w-6xl mx-auto w-full p-4">
          <div className="flex items-center gap-3">
            {/* Input */}
            <input
              type="text"
              placeholder="Ask Revenue Integrity knowledge repo..."
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              className="
          flex-1
          rounded-xl
          px-4 py-3
          text-sm
          bg-white
          border border-red-100
          text-gray-800
          focus:outline-none
          focus:ring-2 focus:ring-red-200
          focus:border-red-200
        "
            />

            {/* Button */}
            <button
              onClick={sendMessage}
              className="
          bg-red-100
          hover:bg-red-200
          text-red-900
          px-6 py-3
          rounded-xl
          text-sm
          font-medium
          border border-red-200
          transition-colors
        "
            >
              Send
            </button>
          </div>
        </div>
      </footer>
    </div>
  );
}
