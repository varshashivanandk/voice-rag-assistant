// Saved conversations (browser storage)

const KEY = "rag-conversations";
const ACTIVE_KEY = "rag-active-conversation";
const MAX_CONVERSATIONS = 30;
const MAX_TURNS_SAVED = 30;
const TEXT_LIMIT = 600;

function shorten(items = []) {
  return items.map((item) => (item.text && item.text.length > TEXT_LIMIT
    ? { ...item, text: `${item.text.slice(0, TEXT_LIMIT)}…` } : item));
}

function slimResult(result) {
  const copy = JSON.parse(JSON.stringify(result));
  delete copy.trace;
  delete copy.analytics;
  if (copy.retrieval) {
    copy.retrieval.chunks = shorten(copy.retrieval.chunks);
    copy.retrieval.rejected = shorten(copy.retrieval.rejected);
  }
  copy.parts = (copy.parts || []).map(slimResult);
  return copy;
}

function read() {
  try {
    const list = JSON.parse(localStorage.getItem(KEY));
    return Array.isArray(list) ? list : [];
  } catch {
    return [];
  }
}

function write(list) {
  let items = list;
  while (items.length) {
    try {
      localStorage.setItem(KEY, JSON.stringify(items));
      return;
    } catch {
      items = items.slice(0, -1); // storage full: drop the oldest
    }
  }
  localStorage.removeItem(KEY);
}

export const loadConversations = () => read().sort((a, b) => b.updated - a.updated);

export function saveConversation({ id, domain, turns }) {
  const saved = turns.slice(-MAX_TURNS_SAVED).map(({ id: turnId, result }) => ({ id: turnId, result: slimResult(result) }));
  const entry = { id, domain: domain || "", title: titleOf(turns), updated: Date.now(), turns: saved };
  write([entry, ...read().filter((c) => c.id !== id)].slice(0, MAX_CONVERSATIONS));
}

export function removeConversation(id) {
  write(read().filter((c) => c.id !== id));
}

export const clearConversations = () => localStorage.removeItem(KEY);

export const getActiveId = () => localStorage.getItem(ACTIVE_KEY) || "";
export const setActiveId = (id) => localStorage.setItem(ACTIVE_KEY, id);

export function titleOf(turns) {
  const first = turns[0]?.result.query || "Conversation";
  return first.length > 60 ? `${first.slice(0, 57)}…` : first;
}

// The fields the server keeps for each turn of a session
export function memoryTurns(turns) {
  return turns.map(({ result: r }) => ({
    query: r.query,
    resolved_query: r.memory?.resolved_query || r.query,
    answer: r.answer,
    status: r.status,
    query_type: r.query_type,
    documents: r.memory?.stored?.documents || [],
    domain: r.memory?.stored?.domain || null,
    topics: r.memory?.stored?.topics || [],
    clarification_reply: r.clarification?.status === "resolved" ? r.query : null,
  }));
}
