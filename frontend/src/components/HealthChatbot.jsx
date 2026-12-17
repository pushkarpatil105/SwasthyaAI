// Adapted from the MedSutra floating chatbot. See docs/chat.md.
import { useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { X, MessageCircle, Send, Bot, RotateCcw, Video } from "lucide-react";
import { offerConsultation } from "./chatConsultation";
import { motion, AnimatePresence } from "motion/react";
import "@fontsource/poppins/600.css";
import { useAuth } from "../context/AuthContext";
import apiClient from "../api/client";

const INITIAL_MESSAGES = [{
  role: "bot",
  content: "Hi! Ask a health question without personal details. I can’t diagnose or handle emergencies.",
}];

const QUICK_OPTIONS = [
  { label: "Check symptoms", route: "/patient/screening" },
  { label: "Find a doctor", route: "/patient/doctors" },
  { label: "Review a lab report", route: "/patient/reports" },
  { label: "What should I ask my doctor?", prompt: "Help me prepare questions for a doctor visit." },
  { label: "How do I track my health?", prompt: "How do I track readings using My health?" },
];

export default function HealthChatbot() {
  const { user } = useAuth();
  const { pathname } = useLocation();
  if (user?.role !== "PATIENT" || !pathname.startsWith("/patient/")) return null;
  return <Chatbot key={user.id ?? user.username} />;
}

function Chatbot() {
  const navigate = useNavigate();
  const request = useRef(null);
  const launcher = useRef(null);
  const panel = useRef(null);
  const [isOpen, setIsOpen] = useState(false);
  const [messages, setMessages] = useState(INITIAL_MESSAGES);
  const [input, setInput] = useState("");
  const [isSending, setIsSending] = useState(false);
  const log = useRef(null);

  useEffect(() => () => request.current?.abort(), []);
  useEffect(() => {
    if (isOpen && log.current) {
      log.current.scrollTop = messages.length === 1 ? 0 : log.current.scrollHeight;
    }
  }, [isOpen, messages, isSending]);
  useEffect(() => {
    if (isOpen) panel.current?.focus({ preventScroll: true });
  }, [isOpen]);

  const close = () => {
    setIsOpen(false);
    requestAnimationFrame(() => launcher.current?.focus({ preventScroll: true }));
  };

  async function sendMessage(raw, label) {
    const message = raw.trim();
    if (!message || request.current) return;
    const controller = new AbortController();
    request.current = controller;
    const history = messages.slice(1).filter(m => !m.tone).slice(-10)
      .map(({role, content}) => ({role, content: content.slice(0, 1500)}));
    setInput("");
    setMessages(current => [...current, {role:"user", content:label || message}]);
    setIsSending(true);
    try {
      const {data} = await apiClient.post("/ai/chat", {message, history},
        {signal: controller.signal, timeout: 155000});
      if (!data?.reply?.trim()) throw new Error("Empty answer");
      if (!controller.signal.aborted) {
        setMessages(current => [...current, {role:"bot", content:data.reply.trim()}]);
      }
    } catch (error) {
      if (controller.signal.aborted) return;
      const content = error.response?.status === 429
        ? "Please wait a minute before sending another question."
        : "I couldn’t get a reply. Try again or use Find a doctor. For emergencies, call local emergency services.";
      setMessages(current => [...current, {role:"bot", tone:"error", content}]);
      setInput(message);
    } finally {
      if (request.current === controller) {
        request.current = null;
        setIsSending(false);
      }
    }
  }

  function handleQuickOption(option) {
    if (option.route) {
      setIsOpen(false);
      navigate(option.route);
    } else {
      sendMessage(option.prompt, option.label);
    }
  }

  const handleSend = () => sendMessage(input);
  return (
    <>
      {/* Chatbot Toggle Button */}
      <AnimatePresence>
        {!isOpen && (
          <motion.button
            initial={{ scale: 0 }}
            animate={{ scale: 1 }}
            exit={{ scale: 0 }}
            ref={launcher} aria-label="Open health chatbot" title="Health chatbot"
            onClick={() => setIsOpen(true)}
            className="fixed bottom-6 right-6 w-16 h-16 bg-[#1F3A5F] text-white rounded-full shadow-2xl hover:bg-[#2A4A6F] transition flex items-center justify-center z-50 group"
            whileHover={{ scale: 1.1 }}
            whileTap={{ scale: 0.9 }}
          >
            <MessageCircle className="w-7 h-7" />
            <span className="absolute -top-1 -right-1 w-4 h-4 bg-[#C0392B] rounded-full animate-pulse"></span>
          </motion.button>
        )}
      </AnimatePresence>

      {/* Chatbot Window */}
      <AnimatePresence>
        {isOpen && (
          <motion.div
            initial={{ opacity: 0, y: 100, scale: 0.8 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 100, scale: 0.8 }}
            ref={panel} role="dialog" aria-label="Health chatbot" tabIndex={-1}
            onKeyDown={e => { if (e.key === "Escape") close(); }}
            className="fixed bottom-3 right-3 sm:bottom-6 sm:right-6 w-96 max-w-[calc(100vw-1.5rem)] h-[600px] max-h-[calc(100dvh-3rem)] outline-none bg-white rounded-2xl shadow-2xl flex flex-col z-50 border border-[#dfe4eb]"
          >
            {/* Header */}
            <div className="bg-gradient-to-r from-[#1F3A5F] to-[#2A4A6F] text-white p-4 rounded-t-2xl flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 bg-white/20 rounded-full flex items-center justify-center">
                  <Bot className="w-6 h-6" />
                </div>
                <div>
                  <h3 style={{ fontFamily: "Poppins, sans-serif", fontWeight: 600 }}>
                    SwasthyaAI Assistant
                  </h3>
                  <p className="text-xs text-white/80">General health information</p>
                </div>
              </div>
              <button
                aria-label="Clear conversation" title="Clear conversation"
                onClick={() => {
                  request.current?.abort();
                  request.current = null;
                  setIsSending(false);
                  setMessages(INITIAL_MESSAGES);
                  setInput("");
                }}
                className="ml-auto w-8 h-8 hover:bg-white/20 rounded-full grid place-items-center"
              >
                <RotateCcw size={17}/>
              </button>
              <button aria-label="Close health chatbot" onClick={close}
                className="w-8 h-8 hover:bg-white/20 rounded-full flex items-center justify-center transition"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Messages */}
            <div ref={log} role="log" aria-live="polite" className="flex-1 overscroll-contain overflow-y-auto p-4 space-y-4 bg-[#F5F7FA]">
              {messages.map((message, index) => (
                <motion.div
                  key={index}
                  initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    className={`flex ${
                      message.role === "user" ? "justify-end" : "justify-start"
                    }`}
                  >
                    <div
                      className={`max-w-[80%] whitespace-pre-wrap [overflow-wrap:anywhere] px-4 py-2 rounded-2xl ${
                        message.role === "user"
                          ? "bg-[#1F3A5F] text-white"
                          : message.tone === "error"
                            ? "bg-[#FFF5F5] border border-[#F5C2C7] text-[#8A1C1C]"
                            : "bg-white border border-[#dfe4eb] text-[#172337]"
                      }`}
                    >
                      {message.role === "bot"
                        ? message.content.split(/\*\*([^*\n]+)\*\*/g).map((part, i) =>
                            i % 2 ? <strong key={i}>{part}</strong> : part)
                        : message.content}
                    </div>
                  </motion.div>
                ))}

              {isSending && (
                <motion.div
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  className="flex justify-start"
                >
                  <div className="max-w-[80%] px-4 py-2 rounded-2xl bg-white border border-[#dfe4eb] text-[#172337]">
                    SwasthyaAI Assistant is thinking...
                  </div>
                </motion.div>
              )}

              {/* Quick Options */}
              {messages.length === 1 && !isSending && (
                <div className="space-y-2">
                  <p className="text-sm text-[#656f7d] text-center">Quick Actions</p>
                  {QUICK_OPTIONS.map((option, index) => (
                    <motion.button
                      key={index}
                      initial={{ opacity: 0, x: -20 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ delay: index * 0.1 }}
                      onClick={() => handleQuickOption(option)}
                      disabled={isSending}
                      className="w-full px-3 py-2 sm:py-2.5 bg-white border border-[#dfe4eb] rounded-xl hover:border-[#1F3A5F] hover:bg-[#1F3A5F]/5 transition text-left"
                    >
                      {option.label}
                    </motion.button>
                  ))}
                </div>
              )}


            </div>

            {offerConsultation(messages) && (
              <div className="shrink-0 border-t border-[#dfe4eb] bg-white px-4 py-3">
                <button type="button" onClick={() => handleQuickOption({route: "/patient/doctors"})}
                  className="flex w-full items-center justify-center gap-2 rounded-xl bg-[#1F3A5F] px-3 py-2.5 text-sm font-semibold text-white hover:bg-[#2A4A6F]">
                  <Video size={18} aria-hidden="true" /> Contact a doctor online
                </button>
                <p className="mt-1.5 text-center text-xs text-slate-600">
                  Choose a verified doctor and time. Chat stays private.
                </p>
              </div>
            )}

            {/* Input */}
            <div className="p-4 border-t border-[#dfe4eb] bg-white rounded-b-2xl">
              <div className="flex gap-2">
                <input
                  type="text" maxLength={1000} aria-label="Chat message" autoComplete="off"
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && !e.nativeEvent.isComposing) {
                      e.preventDefault();
                      handleSend();
                    }
                  }}
                  placeholder="Type your message..."
                  className="flex-1 px-4 py-2 border border-[#dfe4eb] rounded-xl focus:outline-none focus:ring-2 focus:ring-[#1F3A5F]"
                  readOnly={isSending}
                />
                <button
                  aria-label="Send message" onClick={handleSend}
                  disabled={isSending || !input.trim()}
                  className="w-10 h-10 bg-[#1F3A5F] text-white rounded-xl hover:bg-[#2A4A6F] transition flex items-center justify-center disabled:cursor-not-allowed disabled:bg-[#93A3B8]"
                >
                  <Send className="w-5 h-5" />
                </button>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </>
  );
}
