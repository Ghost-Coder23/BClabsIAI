"use client";

import { useState } from "react";
import { ArrowUp, FileCode2, Folder, RefreshCw, Search } from "lucide-react";
import { apiRequest } from "@/lib/api";

type RepositoryEntry = { name: string; path: string; type: string; size: number };
type RepositoryInspection = {
  repository: string;
  private: boolean;
  default_branch: string;
  html_url: string;
  description: string;
  path: string;
  kind: "directory" | "file";
  entries?: RepositoryEntry[];
  truncated?: boolean;
  name?: string;
  sha?: string;
  size?: number;
  content?: string;
};

export function GitHubRepositoryInspector({ projectId }: { projectId: number }) {
  const [path, setPath] = useState("");
  const [pathInput, setPathInput] = useState("");
  const [result, setResult] = useState<RepositoryInspection | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function inspect(nextPath = pathInput) {
    setLoading(true);
    setError("");
    try {
      const query = new URLSearchParams({ project: String(projectId) });
      if (nextPath.trim()) query.set("path", nextPath.trim());
      const response = await apiRequest<RepositoryInspection>(`/github/repository/?${query.toString()}`);
      setResult(response);
      setPath(response.path);
      setPathInput(response.path);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not inspect this repository.");
    } finally {
      setLoading(false);
    }
  }

  function openParent() {
    const parts = path.split("/").filter(Boolean);
    parts.pop();
    const parent = parts.join("/");
    setPathInput(parent);
    void inspect(parent);
  }

  return (
    <section className="registry-panel github-inspector">
      <div className="registry-toolbar">
        <div>
          <h2>Repository explorer</h2>
          <p>Read-only access to the configured GitHub repository. Code changes are not enabled yet.</p>
        </div>
        <button className="secondary-button" onClick={() => void inspect(path)} disabled={loading}>
          {loading ? <RefreshCw size={14} className="spin-icon" /> : <Search size={14} />}
          {loading ? "Inspecting…" : "Inspect repository"}
        </button>
      </div>
      <div className="github-inspector-path">
        <label htmlFor={`github-path-${projectId}`}>Repository path</label>
        <input
          id={`github-path-${projectId}`}
          value={pathInput}
          onChange={(event) => setPathInput(event.target.value)}
          onKeyDown={(event) => { if (event.key === "Enter") void inspect(); }}
          placeholder="Leave blank to inspect the repository root"
          maxLength={500}
        />
        <button className="secondary-button" onClick={() => void inspect()} disabled={loading}>Open path</button>
      </div>
      {error && <div className="registry-error">{error}</div>}
      {result && (
        <div className="github-inspector-result">
          <div className="github-inspector-meta">
            <div><b>{result.repository}</b><span>{result.private ? "Private" : "Public"} · default branch: {result.default_branch}</span></div>
            <a href={result.html_url} target="_blank" rel="noreferrer">Open on GitHub ↗</a>
          </div>
          <div className="github-inspector-location">
            <span>/{result.path}</span>
            {result.path && <button className="secondary-button" onClick={openParent} disabled={loading}><ArrowUp size={13} /> Parent folder</button>}
          </div>
          {result.kind === "directory" ? (
            <div className="github-inspector-entries">
              {(result.entries || []).length === 0 ? <p>This folder is empty.</p> : (result.entries || []).map((entry) => (
                <button className="github-inspector-entry" key={entry.path} onClick={() => { setPathInput(entry.path); void inspect(entry.path); }} disabled={loading}>
                  {entry.type === "dir" ? <Folder size={15} /> : <FileCode2 size={15} />}
                  <span>{entry.name}</span>
                  <small>{entry.type === "dir" ? "Folder" : `${entry.size.toLocaleString()} bytes`}</small>
                </button>
              ))}
              {result.truncated && <p>Only the first 300 entries are shown.</p>}
            </div>
          ) : (
            <div className="github-inspector-file">
              <div><b>{result.name}</b><span>{(result.size || 0).toLocaleString()} bytes · SHA {result.sha?.slice(0, 10)}</span></div>
              <pre>{result.content}</pre>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
