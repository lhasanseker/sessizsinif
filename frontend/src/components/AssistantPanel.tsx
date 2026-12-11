// Sağ alt köşede açılır AI asistan sohbet paneli.
import { useMutation } from "@tanstack/react-query";
import { Bot, Loader2, MessageCircle, Send, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api } from "../api/client";

const EXAMPLES = [
  "Perşembe günü B blokta matkap kullanılabilecek en uygun saat hangisi?",
  "BIL102 dersi neden taşındı?",
  "Şu an hangi laboratuvarlarda ekipman sorunu var?",
  "Salı 10:00'da boş olan 40+ kişilik sınıflar hangileri?",
];

interface Msg {
  role: "user" | "bot";
  text: string;
  source?: string;
  tools?: string[];
}

export function AssistantPanel() {
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState("");
  const [msgs, setMsgs] = useState<Msg[]>([
    { role: "bot", text: "Merhaba! Ders programı, tadilatlar ve ekipman hakkında sorularınızı yanıtlayabilirim. Cevaplarım yalnızca sistemdeki verilere dayanır." },
  ]);
  const endRef = useRef<HTMLDivElement>(null);
  const chat = useMutation({
    mutationFn: api.chat,
    onSuccess: (r) => setMsgs((m) => [...m, { role: "bot", text: r.answer, source: r.source, tools: r.tools.map((t) => t.tool) }]),
    onError: (e: Error) => setMsgs((m) => [...m, { role: "bot", text: `⚠️ ${e.message}` }]),
  });

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [msgs, chat.isPending]);

  const send = (text: string) => {
    const t = text.trim();
    if (!t || chat.isPending) return;
    setMsgs((m) => [...m, { role: "user", text: t }]);
    setInput("");
    chat.mutate(t);
  };

  return (
    <>
      {!open && (
        <button
          onClick={() => setOpen(true)}
          className="fixed bottom-6 right-6 z-40 flex items-center gap-2 rounded-full bg-gradient-to-br from-indigo-600 to-violet-600 px-5 py-3.5 text-sm font-semibold text-white shadow-xl transition hover:scale-105"
        >
          <MessageCircle className="h-5 w-5" /> AI Asistan
        </button>
      )}
      {open && (
        <div className="fixed bottom-6 right-6 z-40 flex h-[min(620px,calc(100vh-6rem))] w-[min(420px,calc(100vw-3rem))] animate-fadeIn flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl">
          <div className="flex items-center gap-2 bg-gradient-to-r from-indigo-600 to-violet-600 px-4 py-3 text-white">
            <Bot className="h-5 w-5" />
            <div className="flex-1">
              <div className="text-sm font-semibold">SessizSınıf Asistanı</div>
              <div className="text-[11px] opacity-80">Veriye dayalı cevaplar</div>
            </div>
            <button onClick={() => setOpen(false)} aria-label="Kapat" className="rounded-lg p-1 hover:bg-white/20">
              <X className="h-5 w-5" />
            </button>
          </div>
          <div className="flex-1 space-y-3 overflow-y-auto bg-slate-50 p-4">
            {msgs.map((m, i) => (
              <div key={i} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
                <div
                  className={`max-w-[85%] whitespace-pre-line rounded-2xl px-3.5 py-2.5 text-sm ${
                    m.role === "user" ? "rounded-br-sm bg-indigo-600 text-white" : "rounded-bl-sm bg-white text-slate-700 shadow-sm ring-1 ring-slate-200"
                  }`}
                >
                  {m.text}
                  {m.source && (
                    <div className="mt-1.5 text-[10px] text-slate-400">
                      {m.source === "GEMINI" ? "Gemini" : "Kural tabanlı"}
                      {m.tools && m.tools.length > 0 && ` · araç: ${m.tools.join(", ")}`}
                    </div>
                  )}
                </div>
              </div>
            ))}
            {chat.isPending && (
              <div className="flex items-center gap-2 text-xs text-slate-400">
                <Loader2 className="h-4 w-4 animate-spin" /> Veriler inceleniyor...
              </div>
            )}
            <div ref={endRef} />
          </div>
          <div className="border-t border-slate-200 bg-white p-3">
            <div className="mb-2 flex gap-1.5 overflow-x-auto pb-1">
              {EXAMPLES.map((e) => (
                <button
                  key={e}
                  onClick={() => send(e)}
                  className="shrink-0 rounded-full bg-indigo-50 px-3 py-1 text-[11px] font-medium text-indigo-700 ring-1 ring-indigo-100 hover:bg-indigo-100"
                >
                  {e}
                </button>
              ))}
            </div>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                send(input);
              }}
              className="flex gap-2"
            >
              <input
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Bir soru yazın..."
                className="flex-1 rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
              />
              <button type="submit" disabled={chat.isPending || !input.trim()} className="rounded-xl bg-indigo-600 px-3 text-white disabled:opacity-50" aria-label="Gönder">
                <Send className="h-4 w-4" />
              </button>
            </form>
          </div>
        </div>
      )}
    </>
  );
}
