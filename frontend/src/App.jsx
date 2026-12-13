import { useEffect, useState } from "react";
import { getDocuments, getDomains } from "./api";
import UploadPanel from "./components/UploadPanel";
import ChatPanel from "./components/ChatPanel";
import AnalyticsDashboard from "./components/AnalyticsDashboard";

export default function App() {
  const [documents, setDocuments] = useState([]);
  const [domains, setDomains] = useState([]);
  const [connection, setConnection] = useState("loading"); // loading | online | offline
  const [libraryOpen, setLibraryOpen] = useState(false);
  const [view, setView] = useState("chat"); // chat | analytics

  async function refresh() {
    try {
      const [docs, names] = await Promise.all([getDocuments(), getDomains()]);
      setDocuments(docs);
      setDomains(names);
      setConnection("online");
    } catch {
      setConnection("offline");
    }
  }

  useEffect(() => {
    refresh();
  }, []);

  function changeView(next) {
    setView(next);
    setLibraryOpen(false);
  }

  return (
    <div className={`app ${view === "analytics" ? "analytics-view" : ""}`}>
      <UploadPanel
        documents={documents}
        domains={domains}
        connection={connection}
        onRetry={refresh}
        onUploaded={refresh}
        open={libraryOpen}
        onClose={() => setLibraryOpen(false)}
        view={view}
        onView={changeView}
      />
      {libraryOpen && <div className="scrim library-scrim" onClick={() => setLibraryOpen(false)} />}
      {/* Chat stays mounted */}
      <div className="chat-host" hidden={view !== "chat"}>
        <ChatPanel domains={domains} documents={documents} onOpenLibrary={() => setLibraryOpen(true)} />
      </div>
      {view === "analytics" && (
        <div className="analytics-host">
          <button className="icon-button menu-button analytics-menu" onClick={() => setLibraryOpen(true)} aria-label="Open library">
            <span aria-hidden="true">☰</span>
          </button>
          <AnalyticsDashboard domains={domains} />
        </div>
      )}
    </div>
  );
}
