import { useEffect, useState } from "react";
import { getDocuments, getDomains } from "./api";
import UploadPanel from "./components/UploadPanel";
import ChatPanel from "./components/ChatPanel";

export default function App() {
  const [documents, setDocuments] = useState([]);
  const [domains, setDomains] = useState([]);

  async function refresh() {
    setDocuments(await getDocuments());
    setDomains(await getDomains());
  }

  useEffect(() => {
    refresh();
  }, []);

  const totalChunks = documents.reduce((sum, d) => sum + d.num_chunks, 0);

  return (
    <>
      <header>
        <h1>RAG Knowledge Assistant</h1>
        <span className="status">
          {documents.length} documents · {totalChunks} chunks
        </span>
      </header>
      <main>
        <UploadPanel documents={documents} onUploaded={refresh} />
        <ChatPanel domains={domains} />
      </main>
    </>
  );
}
