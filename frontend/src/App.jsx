import { useEffect, useState } from "react";
import { getDocuments, getDomains } from "./api";
import UploadPanel from "./components/UploadPanel";
import ChatPanel from "./components/ChatPanel";

export default function App() {
  const [documents, setDocuments] = useState([]);
  const [domains, setDomains] = useState([]);
  const [connection, setConnection] = useState("loading"); // loading | online | offline
  const [libraryOpen, setLibraryOpen] = useState(false);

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

  return (
    <div className="app">
      <UploadPanel
        documents={documents}
        domains={domains}
        connection={connection}
        onRetry={refresh}
        onUploaded={refresh}
        open={libraryOpen}
        onClose={() => setLibraryOpen(false)}
      />
      {libraryOpen && <div className="scrim library-scrim" onClick={() => setLibraryOpen(false)} />}
      <ChatPanel domains={domains} documents={documents} onOpenLibrary={() => setLibraryOpen(true)} />
    </div>
  );
}
