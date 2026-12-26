
import { useState } from "react";
import axios from "axios";
import CytoscapeComponent from "react-cytoscapejs";
import IpdrNetwork from "./IpdrNetwork";
import BankNetwork from "./BankNetwork";
import {
  Shield, LogOut, LayoutDashboard, FolderOpen, MessageSquare,
  Activity, Plus, Send, FileText, Phone, Database,
  ArrowUpRight, Menu, X, RefreshCw, Clock, Users,
  CreditCard, Network, Download
} from "lucide-react";
import "./App.css";

const API = import.meta.env.DEV ? "http://127.0.0.1:8765" : "";

function getEvidenceCount(counts, primaryKey, fallbackKey) {
  const value = counts?.[primaryKey] ?? counts?.[fallbackKey];

  if (value === undefined || value === null) return "Ã¢â‚¬â€";

  const number = Number(value);
  return Number.isFinite(number) ? number : "Ã¢â‚¬â€";
}

function buildGraphElements(records) {
  const numbers = new Set();
  const edges = [];

  records.forEach((record, index) => {
    if (!record.caller || !record.receiver) return;

    numbers.add(String(record.caller));
    numbers.add(String(record.receiver));

    edges.push({
      data: {
        id: `call-${record.id ?? index}`,
        source: `phone-${record.caller}`,
        target: `phone-${record.receiver}`,
        label: record.call_type || "CALL",
        duration: record.duration_seconds ?? 0,
        sourceFile: record.source_file || "Unknown",
        sourceRow: record.source_row ?? "Unknown",
        callDate: record.call_date || "",
        callTime: record.call_time || ""
      }
    });
  });

  const nodes = Array.from(numbers).map(number => ({
    data: {
      id: `phone-${number}`,
      label: number
    }
  }));

  return [...nodes, ...edges];
}

const graphStylesheet = [
  {
    selector: "node",
    style: {
      "background-color": "#315f9e",
      "border-width": 2,
      "border-color": "#8db9f5",
      label: "data(label)",
      color: "#ffffff",
      "font-size": 12,
      "font-weight": 600,
      "text-valign": "center",
      "text-halign": "center",
      width: 65,
      height: 65,
      "text-wrap": "wrap",
      "text-max-width": 90
    }
  },
  {
    selector: "edge",
    style: {
      width: 2,
      "line-color": "#7795bd",
      "target-arrow-color": "#7795bd",
      "target-arrow-shape": "triangle",
      "curve-style": "bezier",
      "arrow-scale": 1.2,
      label: "data(label)",
      color: "#b8c8dd",
      "font-size": 9,
      "text-background-color": "#172438",
      "text-background-opacity": 0.9,
      "text-background-padding": 3
    }
  },
  {
    selector: "node:selected",
    style: {
      "background-color": "#168b79",
      "border-color": "#72e0c4",
      "border-width": 4
    }
  },
  {
    selector: "edge:selected",
    style: {
      width: 4,
      "line-color": "#22b99a",
      "target-arrow-color": "#22b99a"
    }
  }
];

function CdrNetwork({ records }) {
  const elements = buildGraphElements(records);

  if (!records.length) {
    return (
      <div className="network-empty">
        <Network size={30} />
        <h3>No CDR connections available</h3>
        <p>Import CDR records to display the phone network.</p>
      </div>
    );
  }

  if (!elements.some(item => item.data.source)) {
    return (
      <div className="network-empty">
        <p>No valid caller-to-receiver connections found.</p>
      </div>
    );
  }

  return (
    <div className="network-visual">
      <CytoscapeComponent
        elements={elements}
        stylesheet={graphStylesheet}
        layout={{
          name: "cose",
          animate: false,
          nodeRepulsion: 6500,
          idealEdgeLength: 150,
          gravity: 0.3,
          padding: 35
        }}
        style={{
          width: "100%",
          height: "440px"
        }}
        cy={cy => {
          cy.on("tap", "edge", event => {
            const data = event.target.data();

            console.info("Selected CDR connection:", {
              caller: data.source.replace("phone-", ""),
              receiver: data.target.replace("phone-", ""),
              callType: data.label,
              durationSeconds: data.duration,
              sourceFile: data.sourceFile,
              sourceRow: data.sourceRow,
              date: data.callDate,
              time: data.callTime
            });
          });
        }}
      />
    </div>
  );
}

function App() {
  const [token, setToken] = useState("");
  const [user, setUser] = useState(null);
  const [showUsernameEditor, setShowUsernameEditor] = useState(false);
  const [newUsername, setNewUsername] = useState("admin1");
  const [usernameMessage, setUsernameMessage] = useState("");
  const [usernameSaving, setUsernameSaving] = useState(false);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [reportLoading, setReportLoading] = useState(false);

  // Evidence integrity dashboard state
  const [integrityData, setIntegrityData] = useState(null);
  const [integrityLoading, setIntegrityLoading] = useState(false);
  const [integrityError, setIntegrityError] = useState("");
  const [integrityHistory, setIntegrityHistory] = useState([]);

  // Evidence CSV import state
  const [evidenceImportLoading, setEvidenceImportLoading] = useState({
    cdr: false,
    ipdr: false,
    caf: false,
    bank: false
  });

  const [evidenceImportMessages, setEvidenceImportMessages] = useState({});
  const [folderName, setFolderName] = useState("case_1");
  const [folderLinkMessage, setFolderLinkMessage] = useState("");
  const [folderLinkLoading, setFolderLinkLoading] = useState(false);

  const [cases, setCases] = useState([]);
  const [selectedCase, setSelectedCase] = useState(null);
  const [summary, setSummary] = useState(null);
  const [unified, setUnified] = useState(null);
  const [cdrRecords, setCdrRecords] = useState([]);

  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [mobileMenu, setMobileMenu] = useState(false);
  const [activeTab, setActiveTab] = useState("dashboard");
  const [timelineFilter, setTimelineFilter] = useState("ALL");

  const [showCreate, setShowCreate] = useState(false);
  const [newCase, setNewCase] = useState({
    case_number: "",
    title: "",
    description: ""
  });

  const headers = {
    Authorization: `Bearer ${token}`
  };

  async function login(e) {
    e.preventDefault();
    setLoading(true);
    setError("");

    try {
      const response = await axios.post(`${API}/auth/login`, {
        username,
        password
      });

      const data = response.data;
      setToken(data.access_token);
      setUser(data.user);
      setActiveTab("dashboard");

      await loadCases(data.access_token);
    } catch (err) {
      setError(
        err.response?.data?.detail ||
        "Unable to connect to backend."
      );
    } finally {
      setLoading(false);
    }
  }

  async function loadCases(accessToken = token) {
    try {
      const response = await axios.get(`${API}/cases/`, {
        headers: {
          Authorization: `Bearer ${accessToken}`
        }
      });

      setCases(response.data);
    } catch (err) {
      setError(
        err.response?.data?.detail ||
        "Could not load cases."
      );
    }
  }

  async function createCase(e) {
    e.preventDefault();
    setError("");

    try {
      const response = await axios.post(
        `${API}/cases/`,
        newCase,
        { headers }
      );

      setCases(prev => [response.data, ...prev]);
      setSelectedCase(response.data);

      setNewCase({
        case_number: "",
        title: "",
        description: ""
      });

      setShowCreate(false);
      await loadCaseData(response.data);
    } catch (err) {
      setError(
        err.response?.data?.detail ||
        "Could not create case."
      );
    }
  }

  async function loadCaseData(caseItem) {
    setSelectedCase(caseItem);
    setActiveTab("case");
    setMessages([]);
    setSummary(null);
    setUnified(null);
    setCdrRecords([]);
    setIntegrityData(null);
    setIntegrityHistory([]);
    setIntegrityError("");
    setError("");

    try {
      const [
        summaryResult,
        unifiedResult,
        cdrResult
      ] = await Promise.all([
        axios.get(
          `${API}/cases/${caseItem.id}/analysis/summary`,
          { headers }
        ),
        axios.get(
          `${API}/cases/${caseItem.id}/analysis/unified`,
          { headers }
        ),
        axios.get(
          `${API}/cases/${caseItem.id}/analysis/records`,
          { headers }
        )
      ]);

      setSummary(summaryResult.data);
      setUnified(unifiedResult.data);
      setCdrRecords(cdrResult.data.records || []);

      try {
        const historyResult = await axios.get(
          `${API}/cases/${caseItem.id}/evidence/history`,
          { headers }
        );
        setIntegrityHistory(historyResult.data.history || []);
      } catch {
        setIntegrityHistory([]);
      }
    } catch (err) {
      setError(
        err.response?.data?.detail ||
        "Case opened, but some analysis data could not be loaded."
      );
    }
  }

  // Import linked evidence CSV files into the case database
  async function importEvidence(type) {
    if (!selectedCase) return;

    setEvidenceImportLoading(prev => ({ ...prev, [type]: true }));
    setEvidenceImportMessages(prev => ({ ...prev, [type]: "" }));

    try {
      const response = await axios.post(
        `${API}/cases/${selectedCase.id}/evidence/${type}/import`,
        {},
        { headers }
      );

      const result = response.data || {};
      const inserted = result.inserted_records ?? 0;
      const rejected = result.rejected_records ?? 0;

      setEvidenceImportMessages(prev => ({
        ...prev,
        [type]: `Import completed! Inserted: ${inserted}, Rejected: ${rejected}`
      }));

      const [summaryResult, unifiedResult, cdrResult] = await Promise.all([
        axios.get(`${API}/cases/${selectedCase.id}/analysis/summary`, { headers }),
        axios.get(`${API}/cases/${selectedCase.id}/analysis/unified`, { headers }),
        axios.get(`${API}/cases/${selectedCase.id}/analysis/records`, { headers })
      ]);

      setSummary(summaryResult.data);
      setUnified(unifiedResult.data);
      setCdrRecords(cdrResult.data.records || []);

    } catch (err) {
      const detail = err.response?.data?.detail;

      setEvidenceImportMessages(prev => ({
        ...prev,
        [type]: detail
          ? (typeof detail === "string" ? detail : JSON.stringify(detail))
          : err.message || "Evidence import failed."
      }));
    } finally {
      setEvidenceImportLoading(prev => ({ ...prev, [type]: false }));
    }
  }

  // INTEGRITY_DASHBOARD_ADDED
  async function scanEvidenceIntegrity() {
    if (!selectedCase) return;

    setIntegrityLoading(true);
    setIntegrityError("");

    try {
      const response = await axios.get(
        `${API}/cases/${selectedCase.id}/evidence/scan`,
        { headers }
      );

      setIntegrityData(response.data);

      try {
        const historyResult = await axios.get(
          `${API}/cases/${selectedCase.id}/evidence/history`,
          { headers }
        );
        setIntegrityHistory(historyResult.data.history || []);
      } catch {
        setIntegrityError("Scan completed, but scan history could not be loaded.");
      }
    } catch (err) {
      console.error("Evidence integrity scan failed:", err);
      const detail = err.response?.data?.detail;
      setIntegrityError(
        detail
          ? `Scan failed (${err.response?.status || "error"}): ${typeof detail === "string" ? detail : JSON.stringify(detail)}`
          : `Scan failed (${err.response?.status || "network error"}): ${err.message}`
      );
    } finally {
      setIntegrityLoading(false);
    }
  }
  async function linkEvidenceFolder(e) {
    e.preventDefault();

    if (!selectedCase || !folderName.trim()) return;

    setFolderLinkLoading(true);
    setFolderLinkMessage("");
    setIntegrityError("");

    try {
      const response = await axios.post(
        `${API}/cases/${selectedCase.id}/folder`,
        { folder_name: folderName.trim() },
        { headers }
      );

      setFolderLinkMessage(
        response.data.status || "Folder linked successfully."
      );

      await scanEvidenceIntegrity();
    } catch (err) {
      setFolderLinkMessage(
        err.response?.data?.detail || "Could not link evidence folder."
      );
    } finally {
      setFolderLinkLoading(false);
    }
  }

  async function downloadReport() {
    if (!selectedCase) return;

    setReportLoading(true);
    setError("");

    try {
      const response = await axios.get(
        `${API}/cases/${selectedCase.id}/reports/docx`,
        {
          headers,
          responseType: "blob"
        }
      );

      const blob = new Blob(
        [response.data],
        {
          type: "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        }
      );

      const url = window.URL.createObjectURL(blob);
      const link = document.createElement("a");

      link.href = url;
      link.download = `investigation_report_case_${selectedCase.id}.docx`;

      document.body.appendChild(link);
      link.click();
      link.remove();

      window.URL.revokeObjectURL(url);
    } catch (err) {
      let message = "Unable to generate investigation report.";

      if (err.response?.data instanceof Blob) {
        try {
          const errorData = JSON.parse(
            await err.response.data.text()
          );
          message = errorData.detail || message;
        } catch {
          // Keep default error.
        }
      } else {
        message = err.response?.data?.detail || message;
      }

      setError(message);
    } finally {
      setReportLoading(false);
    }
  }

  async function sendQuestion(e) {
    e.preventDefault();

    if (!question.trim() || !selectedCase) return;

    const currentQuestion = question.trim();

    setMessages(prev => [
      ...prev,
      { role: "user", text: currentQuestion }
    ]);

    setQuestion("");

    try {
      const response = await axios.post(
        `${API}/cases/${selectedCase.id}/chat`,
        { question: currentQuestion },
        { headers }
      );

      setMessages(prev => [
        ...prev,
        {
          role: "assistant",
          text: response.data.answer,
          sources: response.data.sources || []
        }
      ]);
    } catch (err) {
      setMessages(prev => [
        ...prev,
        {
          role: "assistant",
          text:
            err.response?.data?.detail ||
            "Unable to process this question."
        }
      ]);
    }
  }

  async function changeUsername(e) {
    e.preventDefault();
    setUsernameMessage("");

    const cleanedUsername = newUsername.trim();

    if (!cleanedUsername) {
      setUsernameMessage("Please enter a username.");
      return;
    }

    setUsernameSaving(true);

    try {
      const response = await axios.patch(
        `${API}/admin/me/username`,
        { username: cleanedUsername },
        { headers }
      );

      setUser(prev => ({
        ...prev,
        username: response.data.username
      }));

      setNewUsername("");
      setShowUsernameEditor(false);
      setUsernameMessage("Username changed successfully.");
    } catch (err) {
      setUsernameMessage(
        err.response?.data?.detail ||
        "Unable to change username."
      );
    } finally {
      setUsernameSaving(false);
    }
  }
  async function logout() {
    try {
      await axios.post(
        `${API}/auth/logout`,
        {},
        { headers }
      );
    } catch {
      // Clear local session even if server is unavailable.
    }

    setToken("");
    setUser(null);
    setCases([]);
    setSelectedCase(null);
    setMessages([]);
    setSummary(null);
    setUnified(null);
    setCdrRecords([]);
    setIntegrityData(null);
    setIntegrityHistory([]);
    setIntegrityError("");
    setPassword("");
    setQuestion("");
    setActiveTab("dashboard");
  }

  if (!user) {
    return (
      <div className="login-page">
        <div className="login-decoration">
          <div className="decoration-circle circle-one"></div>
          <div className="decoration-circle circle-two"></div>

          <div className="login-brand">
            <div className="brand-icon">
              <Shield size={27} />
            </div>
            <span>AI INVESTIGATION SYSTEM</span>
          </div>

          <div className="login-message">
            <span className="eyebrow">
              SECURE INVESTIGATION WORKSPACE
            </span>

            <h1>
              Evidence.<br />
              Intelligence.<br />
              <span>Clarity.</span>
            </h1>

            <p>
              A local investigation workspace for organising
              evidence and exploring case information.
            </p>
          </div>

          <div className="login-footer">
            LOCAL DEVELOPMENT PROTOTYPE Ã‚Â· 2026
          </div>
        </div>

        <div className="login-form-side">
          <form className="login-card" onSubmit={login}>
            <div className="mobile-brand">
              <Shield size={25} /> INVESTIGATION SYSTEM
            </div>

            <span className="eyebrow">WELCOME BACK</span>
            <h2>Officer Login</h2>

            <p className="muted">
              Sign in to access your investigation workspace.
            </p>

            <label>Username</label>
            <input
              value={username}
              onChange={e => setUsername(e.target.value)}
              placeholder="Enter your username"
              required
            />

            <label>Password</label>
            <input
              type="password"
              value={password}
              onChange={e => setPassword(e.target.value)}
              placeholder="Enter your password"
              required
            />

            {error && <div className="error-box">{error}</div>}

            <button
              className="primary-button login-button"
              disabled={loading}
            >
              {loading ? "Signing in..." : "Sign in securely"}
              <ArrowUpRight size={18} />
            </button>

            <div className="login-security">
              <Shield size={15} />
              Local backend authentication
            </div>
          </form>
        </div>
      </div>
    );
  }

  const navItems = [
    {
      id: "dashboard",
      label: "Overview",
      icon: LayoutDashboard
    },
    {
      id: "cases",
      label: "My Cases",
      icon: FolderOpen
    }
  ];

  const counts = unified?.evidence_counts || {};

  const cdrCount = getEvidenceCount(counts, "cdr_records", "cdr");
  const ipdrCount = getEvidenceCount(counts, "ipdr_records", "ipdr");
  const cafCount = getEvidenceCount(counts, "caf_records", "caf");
  const bankCount = getEvidenceCount(counts, "bank_records", "bank");

  const allCounts = [cdrCount, ipdrCount, cafCount, bankCount];

  const totalEvidence = allCounts.every(
    value => typeof value === "number"
  )
    ? allCounts.reduce((total, value) => total + value, 0)
    : "Ã¢â‚¬â€";

  return (
    <div className="app-shell">
      <aside className={`sidebar ${mobileMenu ? "sidebar-open" : ""}`}>
        <div className="sidebar-brand">
          <div className="brand-icon">
            <Shield size={23} />
          </div>

          <div>
            <strong>INVESTIGATION</strong>
            <span>INTELLIGENCE WORKSPACE</span>
          </div>

          <button
            className="mobile-close"
            onClick={() => setMobileMenu(false)}
          >
            <X />
          </button>
        </div>

        <div className="nav-caption">WORKSPACE</div>

        {navItems.map(item => (
          <button
            key={item.id}
            className={`nav-item ${
              activeTab === item.id ? "nav-active" : ""
            }`}
            onClick={() => {
              setActiveTab(item.id);
              setSelectedCase(null);
              setMobileMenu(false);
            }}
          >
            <item.icon size={19} />
            {item.label}
          </button>
        ))}

        <div className="nav-caption cases-caption">YOUR CASES</div>

        <div className="sidebar-case-list">
          {cases.map(item => (
            <button
              key={item.id}
              className={`case-nav-item ${
                selectedCase?.id === item.id ? "case-nav-active" : ""
              }`}
              onClick={() => {
                loadCaseData(item);
                setMobileMenu(false);
              }}
            >
              <span className="case-dot"></span>
              <span>{item.case_number}</span>
            </button>
          ))}
        </div>

        <div className="sidebar-bottom">
          <div className="user-profile">
            <div className="avatar">
              {user.username.slice(0, 1).toUpperCase()}
            </div>

            <div className="user-info">
              <strong>{user.username}</strong>
              <span>Investigating Officer</span>
            </div>

            <button
              className="logout-button"
              onClick={logout}
              title="Logout"
            >
              <LogOut size={18} />
            </button>
          </div>

          <div className="username-editor">
            <button
              type="button"
              className="change-username-button"
              onClick={() => {
                setShowUsernameEditor(!showUsernameEditor);
                setUsernameMessage("");
              }}
            >
              Change Username
            </button>

            {showUsernameEditor && (
              <form onSubmit={changeUsername} className="username-form">
                <input
                  type="text"
                  value={newUsername}
                  onChange={(e) => setNewUsername(e.target.value)}
                  placeholder="Enter new username"
                  minLength={3}
                  maxLength={80}
                  pattern="[a-zA-Z0-9._-]+"
                  required
                />

                <button type="submit" disabled={usernameSaving}>
                  {usernameSaving ? "Saving..." : "Save Username"}
                </button>
              </form>
            )}

            {usernameMessage && (
              <p className="username-message">{usernameMessage}</p>
            )}
          </div>

          <div className="offline-indicator">
            <span></span> LOCAL BACKEND SESSION
          </div>
        </div>
      </aside>

      {mobileMenu && (
        <div
          className="mobile-overlay"
          onClick={() => setMobileMenu(false)}
        ></div>
      )}

      <main className="main-content">
        <header className="topbar">
          <button
            className="menu-button"
            onClick={() => setMobileMenu(true)}
          >
            <Menu />
          </button>

          <div className="breadcrumb">
            Workspace <span>/</span>{" "}
            {
              selectedCase
                ? selectedCase.case_number
                : activeTab === "cases"
                  ? "My Cases"
                  : "Overview"
            }
          </div>

          <div className="topbar-right">
            <span className="status-pill">
              <span></span> LOCAL SYSTEM
            </span>

            <div className="top-avatar">
              {user.username.slice(0, 1).toUpperCase()}
            </div>
          </div>
        </header>

        <div className="page-content">
          {error && (
            <div className="error-box global-error">
              {error}
              <button onClick={() => setError("")}>Dismiss</button>
            </div>
          )}

          {activeTab === "dashboard" && (
            <>
              <div className="page-heading">
                <div>
                  <span className="eyebrow">INVESTIGATION OVERVIEW</span>
                  <h1>Good evening, {user.username}.</h1>
                  <p>Welcome to your investigation workspace.</p>
                </div>

                <button
                  className="primary-button"
                  onClick={() => setShowCreate(true)}
                >
                  <Plus size={18} /> New case
                </button>
              </div>

              <div className="stats-grid">
                <StatCard
                  icon={FolderOpen}
                  label="Assigned cases"
                  value={cases.length}
                />

                <StatCard
                  icon={Activity}
                  label="Open cases"
                  value={cases.filter(c => c.status === "open").length}
                />

                <StatCard
                  icon={Database}
                  label="Evidence records"
                  value="Open a case"
                />
              </div>

              <section className="content-card">
                <div className="section-heading">
                  <div>
                    <h2>Recent investigations</h2>
                    <p>Your assigned investigation cases.</p>
                  </div>

                  <button
                    className="text-button"
                    onClick={() => loadCases()}
                  >
                    <RefreshCw size={15} /> Refresh
                  </button>
                </div>

                <CaseTable cases={cases} onSelect={loadCaseData} />
              </section>
            </>
          )}

          {activeTab === "cases" && (
            <>
              <div className="page-heading">
                <div>
                  <span className="eyebrow">CASE MANAGEMENT</span>
                  <h1>My investigations</h1>
                  <p>Manage and explore your assigned cases.</p>
                </div>

                <button
                  className="primary-button"
                  onClick={() => setShowCreate(true)}
                >
                  <Plus size={18} /> New case
                </button>
              </div>

              <section className="content-card">
                <CaseTable cases={cases} onSelect={loadCaseData} />
              </section>
            </>
          )}

          {activeTab === "case" && selectedCase && (
            <>
              <div className="page-heading">
                <div>
                  <span className="eyebrow">
                    CASE WORKSPACE Ã‚Â· {selectedCase.case_number}
                  </span>

                  <h1>{selectedCase.title}</h1>

                  <p>
                    {selectedCase.description ||
                      "No case description provided."}
                  </p>
                </div>

                <div className="case-heading-actions">
                  <span className="status-pill">
                    <span></span>{selectedCase.status}
                  </span>

                  <button
                    className="primary-button"
                    onClick={downloadReport}
                    disabled={reportLoading}
                  >
                    <Download size={17} />
                    {reportLoading
                      ? "Generating report..."
                      : "Download report"}
                  </button>
                </div>
              </div>

              <div className="stats-grid">
                <StatCard icon={Phone} label="CDR records" value={cdrCount} />
                <StatCard icon={Database} label="IPDR records" value={ipdrCount} />
                <StatCard icon={FileText} label="CAF records" value={cafCount} />
                <StatCard icon={CreditCard} label="Bank records" value={bankCount} />
              </div>

              {/* Evidence CSV Import */}
              <section className="content-card">
                <div className="section-heading">
                  <div>
                    <h2>Evidence Data Import</h2>
                    <p>Import linked CDR, IPDR, CAF and Bank CSV files into this investigation.</p>
                  </div>
                </div>

                <div style={{
                  display: "flex",
                  gap: "12px",
                  flexWrap: "wrap"
                }}>
                  {[
                    { type: "cdr", label: "Import CDR" },
                    { type: "ipdr", label: "Import IPDR" },
                    { type: "caf", label: "Import CAF" },
                    { type: "bank", label: "Import Bank" }
                  ].map(item => (
                    <button
                      key={item.type}
                      type="button"
                      className="primary-button"
                      onClick={() => importEvidence(item.type)}
                      disabled={evidenceImportLoading[item.type]}
                    >
                      {evidenceImportLoading[item.type]
                        ? "Importing..."
                        : item.label}
                    </button>
                  ))}
                </div>

                {Object.entries(evidenceImportMessages).map(([type, message]) => (
                  message && (
                    <p key={type} role="status" style={{ marginTop: "10px" }}>
                      <strong>{type.toUpperCase()}:</strong> {message}
                    </p>
                  )
                ))}
              </section>

              {/* Evidence Integrity Dashboard */}
              <section className="content-card integrity-card">
                <div className="section-heading">
                  <div>
                    <h2>Evidence Integrity</h2>
                    <p>
                      SHA-256 verification of evidence files registered
                      for this investigation.
                    </p>
                  </div>

                  <button
                    className="primary-button"
                    onClick={scanEvidenceIntegrity}
                    disabled={integrityLoading}
                  >
                    <RefreshCw size={16} />
                    {integrityLoading ? "Scanning..." : "Scan evidence"}
                  </button>
                </div>

                <form
                  onSubmit={linkEvidenceFolder}
                  style={{
                    display: "flex",
                    gap: "10px",
                    alignItems: "center",
                    flexWrap: "wrap",
                    marginBottom: "18px"
                  }}
                >
                  <input
                    type="text"
                    value={folderName}
                    onChange={(e) => setFolderName(e.target.value)}
                    placeholder="Evidence folder name"
                    aria-label="Evidence folder name"
                    required
                    style={{
                      padding: "10px 12px",
                      borderRadius: "8px",
                      border: "1px solid #ccc",
                      minWidth: "180px"
                    }}
                  />
                  <button
                    type="submit"
                    className="primary-button"
                    disabled={folderLinkLoading}
                  >
                    {folderLinkLoading ? "Linking..." : "Link Folder"}
                  </button>
                </form>

                {folderLinkMessage && (
                  <div
                    className="integrity-error"
                    role="status"
                    style={{ marginBottom: "12px" }}
                  >
                    {folderLinkMessage}
                  </div>
                )}

                {integrityError && (
                  <div className="integrity-error">
                    {integrityError}
                  </div>
                )}

                {!integrityData && !integrityLoading && (
                  <div className="integrity-empty">
                    <Shield size={28} />
                    <p>No integrity scan loaded yet.</p>
                    <span>Click Scan evidence to verify case files.</span>
                  </div>
                )}

                {integrityLoading && (
                  <p className="muted">Calculating SHA-256 hashes...</p>
                )}

                {integrityData && (
                  <>
                    {/* INTEGRITY_ALERTS_ADDED */}
                    {(() => {
                      const files = integrityData.files || [];
                      const alerts = files.filter(file =>
                        ["MODIFIED", "MISSING", "REJECTED"].includes(
                          String(file.status).toUpperCase()
                        )
                      );

                      return alerts.length > 0 ? (
                        <div className="integrity-alert integrity-alert-danger">
                          <div className="integrity-alert-title">
                            <Shield size={20} />
                            <strong>Evidence integrity warning</strong>
                          </div>
                          <p>
                            {alerts.length} evidence file(s) need attention.
                            Review the affected files below.
                          </p>
                          <ul>
                            {alerts.map((file, index) => (
                              <li key={`${file.file}-${index}`}>
                                <strong>{file.file}</strong>
                                {" — "}
                                {String(file.status).toUpperCase()}
                              </li>
                            ))}
                          </ul>
                        </div>
                      ) : (
                        <div className="integrity-alert integrity-alert-success">
                          <div className="integrity-alert-title">
                            <Shield size={20} />
                            <strong> No integrity issues detected</strong>
                          </div>
                          <p>
                            No modified, missing, or rejected files were
                            reported in this scan.
                          </p>
                        </div>
                      );
                    })()}
                    <div className="integrity-summary">
                      {Object.entries(
                        integrityData.status_counts || {}
                      ).map(([status, count]) => (
                        <div className="integrity-stat" key={status}>
                          <span>{status}</span>
                          <strong>{count}</strong>
                        </div>
                      ))}
                    </div>

                    <div className="integrity-table-wrap">
                      <table className="integrity-table">
                        <thead>
                          <tr>
                            <th>Evidence file</th>
                            <th>Status</th>
                            <th>Size</th>
                            <th>SHA-256</th>
                          </tr>
                        </thead>

                        <tbody>
                          {(integrityData.files || []).map((file, index) => (
                            <tr key={`${file.file}-${index}`}>
                              <td>
                                <strong>{file.file}</strong>
                                {file.data_rows !== undefined && (
                                  <small>{file.data_rows} data rows</small>
                                )}
                              </td>

                              <td>
                                <span className={`integrity-badge ${String(file.status).toLowerCase()}`}>
                                  {file.status}
                                </span>
                              </td>

                              <td>
                                {file.file_size !== undefined
                                  ? `${file.file_size} bytes`
                                  : "â€”"}
                              </td>

                              <td className="hash-cell">
                                {file.sha256 || file.baseline_sha256 || "â€”"}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>

                    <p className="integrity-note">
                      {integrityData.integrity_note}
                    </p>

                    <p className="muted">
                      Folder: {integrityData.folder} Â·
                      Files found: {integrityData.files_found}
                    </p>
                  </>
                )}
              </section>

              <section className="content-card scan-history-card">
                <div className="section-heading">
                  <div>
                    <h2>Evidence Scan History</h2>
                    <p>Previously recorded evidence integrity scans.</p>
                  </div>
                  <span className="history-count">
                    {integrityHistory.length} scan(s)
                  </span>
                </div>

                {integrityHistory.length > 0 ? (
                  <div className="history-list">
                    {integrityHistory.map((scan) => (
                      <div className="history-item" key={scan.id}>
                        <div className="history-item-heading">
                          <div>
                            <strong>Scan #{scan.id}</strong>
                            <p>{new Date(scan.scanned_at).toLocaleString()}</p>
                          </div>
                          <span className="history-officer">
                            Officer ID: {scan.scanned_by}
                          </span>
                        </div>

                        <div className="history-stats">
                          <div>
                            <span>Files found</span>
                            <strong>{scan.files_found}</strong>
                          </div>

                          {Object.entries(scan.status_counts || {}).map(
                            ([status, count]) => (
                              <div key={status}>
                                <span>{status}</span>
                                <strong>{count}</strong>
                              </div>
                            )
                          )}
                        </div>

                        <details className="history-details">
                          <summary>View scanned file results</summary>
                          <div className="history-file-list">
                            {(scan.files || []).map((file, index) => (
                              <div
                                className="history-file-row"
                                key={`${file.file}-${index}`}
                              >
                                <strong>{file.file}</strong>
                                <span className={`integrity-badge ${String(file.status).toLowerCase()}`}>
                                  {file.status}
                                </span>
                              </div>
                            ))}
                          </div>
                        </details>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="muted">
                    No scan history available yet. Run an evidence integrity
                    scan to record the first entry.
                  </p>
                )}
              </section>

              <section className="content-card">
                <div className="section-heading">
                  <div>
                    <h2>Case analysis</h2>
                    <p>Summary from imported synthetic evidence records.</p>
                  </div>

                  <button
                    className="text-button"
                    onClick={() => loadCaseData(selectedCase)}
                  >
                    <RefreshCw size={15} /> Refresh
                  </button>
                </div>

                {summary ? (
                  <div className="analysis-grid">
                    <div className="analysis-metric">
                      <span>Total calls</span>
                      <strong>{summary.total_calls}</strong>
                    </div>

                    <div className="analysis-metric">
                      <span>Total duration</span>
                      <strong>{summary.total_duration_seconds} sec</strong>
                    </div>

                    <div className="analysis-metric">
                      <span>Unique numbers</span>
                      <strong>{summary.unique_numbers}</strong>
                    </div>
                  </div>
                ) : (
                  <p className="muted">Analysis summary unavailable.</p>
                )}
              </section>

              <section className="content-card">
                <div className="section-heading">
                  <div>
                    <h2>
                      <Network size={19} /> CDR phone network
                    </h2>
                    <p>
                      Directed caller-to-receiver connections from imported CDR records.
                    </p>
                  </div>

                  <span className="mode-label">
                    {cdrRecords.length} CALL RECORDS
                  </span>
                </div>

                <CdrNetwork records={cdrRecords} />

                <p className="network-disclaimer">
                  Each arrow represents a recorded CDR event, not proof
                  of who used a phone or the purpose of a call. Select an
                  edge to inspect its source details in the browser console.
                </p>
              </section><section className="content-card">
  <div className="section-heading">
    <div>
      <h2><Network size={19} /> IPDR subscriber network</h2>
      <p>Subscriber-to-IP relationships and recorded data sessions.</p>
    </div>
    <span className="mode-label">
      {unified?.ipdr_subscriber_matches?.length ?? 0} IPDR SESSIONS
    </span>
  </div>

  <IpdrNetwork records={unified?.ipdr_subscriber_matches || []} />
</section>Get-ChildItem "$env:LOCALAPPDATA\AIInvestigationSystem" -Recurse -File |
Select-Object FullName, Length, LastWriteTime |
Sort-Object LastWriteTime -Descending |
Select-Object -First 20


              <section className="content-card">
  <div className="section-heading">
    <div>
      <h2><Network size={19} /> Bank transaction network</h2>
      <p>Account-to-account relationships from recorded transactions.</p>
    </div>
    <span className="mode-label">
      {unified?.bank_transactions?.length ?? 0} TRANSACTIONS
    </span>
  </div>

  <BankNetwork records={unified?.bank_transactions || []} />
</section>
<section className="content-card">
                <div className="section-heading">
                  <div>
                    <h2>
                      <Network size={19} /> Unified investigation overview
                    </h2>
                    <p>
                      Combined results from the imported case evidence.
                    </p>
                  </div>

                  <span className="mode-label">DATABASE ANALYSIS</span>
                </div>

                {unified ? (
                  <>
                    <p className="muted">
                      Total imported evidence records:{" "}
                      <strong>{totalEvidence}</strong>
                    </p>

                    <h3 className="subsection-title">
                      <Users size={17} /> CDR to subscriber matches
                    </h3>

                    <RecordList
                      records={unified.subscriber_matches}
                      emptyText="No exact CDR-to-CAF subscriber matches found."
                    />

                    <h3 className="subsection-title">
                      <Database size={17} /> IPDR to subscriber matches
                    </h3>

                    <RecordList
                      records={unified.ipdr_subscriber_matches}
                      emptyText="No exact IPDR-to-CAF subscriber matches found."
                    />

                    <h3 className="subsection-title">
                      <CreditCard size={17} /> Bank transactions
                    </h3>

                    <RecordList
                      records={unified.bank_transactions}
                      emptyText="No bank transactions found."
                    />
                  </>
                ) : (
                  <p className="muted">
                    Unified analysis unavailable. Try Refresh.
                  </p>
                )}
              </section>

              <section className="content-card">
                <div className="section-heading">
                  <div>
                    <h2>
                      <Clock size={19} /> Unified investigation timeline
                    </h2>
                    <p>
                      Events gathered from the imported evidence records.
                    </p>
                  </div>

                  <span className="mode-label">
                    {unified?.timeline?.length ?? 0} EVENTS
                  </span>
                </div>

                {unified?.timeline?.length > 0 ? (
  <>
    <div className="timeline-filter-row" style={{display:"flex",flexWrap:"wrap",gap:"8px",marginBottom:"20px"}}>
      {["ALL","CDR","IPDR","BANK"].map((filter) => (
        <button
          key={filter}
          type="button"
          onClick={() => setTimelineFilter(filter)}
          style={{
            padding:"8px 15px",
            borderRadius:"8px",
            border:"1px solid #52739b",
            background:timelineFilter === filter ? "#315f9e" : "transparent",
            color:"#ffffff",
            cursor:"pointer",
            fontWeight:600
          }}
        >
          {filter === "ALL" ? "All events" : filter}
        </button>
      ))}
    </div>
    <div className="timeline-list">
      {unified.timeline
        .filter((event) => {
          const type = String(event.event_type || event.type || event.source_type || "").toUpperCase();
          if (timelineFilter === "ALL") return true;
          return type.includes(timelineFilter);
        })
        .map((event,index) => (
          <div className="timeline-item" key={index}>
            <div className="timeline-marker"></div>
            <div className="timeline-content">
              <strong>{event.event_type || event.type || event.source_type || "Evidence event"}</strong>
              <RecordList records={[event]} emptyText="" />
            </div>
          </div>
        ))}
    </div>
  </>
) : (
  <p className="muted">No timeline events available.</p>
)}
              </section>

              <section className="content-card chat-card">
                <div className="section-heading">
                  <div>
                    <h2>
                      <MessageSquare size={19} /> Evidence chat
                    </h2>
                    <p>Ask questions about the imported case evidence.</p>
                  </div>

                  <span className="mode-label">RULE-BASED MVP</span>
                </div>

                <div className="chat-messages">
                  {messages.length === 0 && (
                    <div className="chat-empty">
                      <div className="chat-empty-icon">
                        <MessageSquare size={24} />
                      </div>

                      <h3>Explore your case evidence</h3>
                      <p>Ask a question using the available demo evidence.</p>

                      <div className="suggestion-list">
                        {[
                          "Show me the evidence count",
                          "Show bank transactions for DEMO1001",
                          "Show subscriber details for 9876543210"
                        ].map(q => (
                          <button
                            key={q}
                            onClick={() => setQuestion(q)}
                          >
                            {q} <ArrowUpRight size={14} />
                          </button>
                        ))}
                      </div>
                    </div>
                  )}

                  {messages.map((msg, index) => (
                    <div
                      key={index}
                      className={`chat-message ${msg.role}`}
                    >
                      <div className="message-avatar">
                        {msg.role === "user" ? "U" : <Shield size={17} />}
                      </div>

                      <div className="message-body">
                        <strong>
                          {msg.role === "user"
                            ? "You"
                            : "Investigation Assistant"}
                        </strong>

                        <p>{msg.text}</p>

                        {msg.sources?.length > 0 && (
                          <div className="source-list">
                            {msg.sources.map((source, i) => (
                              <span key={i}>
                                {source.source_file ||
                                  source.type ||
                                  "Evidence source"}

                                {source.source_row
                                  ? ` Ã‚Â· Row ${source.source_row}`
                                  : ""}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    </div>
                  ))}
                </div>

                <form className="chat-input-area" onSubmit={sendQuestion}>
                  <input
                    value={question}
                    onChange={e => setQuestion(e.target.value)}
                    placeholder="Ask about the case evidence..."
                  />

                  <button
                    className="primary-button send-button"
                    disabled={!question.trim()}
                  >
                    <Send size={17} />
                  </button>
                </form>

                <p className="chat-disclaimer">
                  Prototype: responses use predefined database queries,
                  not a language model. Verify all findings against
                  original evidence.
                </p>
              </section>
            </>
          )}
        </div>
      </main>

      {showCreate && (
        <div className="modal-overlay">
          <form className="modal-card" onSubmit={createCase}>
            <div className="modal-heading">
              <div>
                <span className="eyebrow">CASE MANAGEMENT</span>
                <h2>Create investigation</h2>
              </div>

              <button
                type="button"
                className="modal-close"
                onClick={() => setShowCreate(false)}
              >
                <X />
              </button>
            </div>

            <label>Case number</label>

            <input
              required
              value={newCase.case_number}
              onChange={e =>
                setNewCase({
                  ...newCase,
                  case_number: e.target.value
                })
              }
              placeholder="e.g. DEMO-002"
            />

            <label>Case title</label>

            <input
              required
              value={newCase.title}
              onChange={e =>
                setNewCase({
                  ...newCase,
                  title: e.target.value
                })
              }
              placeholder="Investigation title"
            />

            <label>Description</label>

            <textarea
              rows="3"
              value={newCase.description}
              onChange={e =>
                setNewCase({
                  ...newCase,
                  description: e.target.value
                })
              }
              placeholder="Brief case description"
            />

            <div className="modal-actions">
              <button
                type="button"
                className="secondary-button"
                onClick={() => setShowCreate(false)}
              >
                Cancel
              </button>

              <button className="primary-button">
                Create case <ArrowUpRight size={17} />
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}

function StatCard({ icon: Icon, label, value }) {
  return (
    <div className="stat-card">
      <div className="stat-icon">
        <Icon size={20} />
      </div>

      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function formatValue(value) {
  if (value === null || value === undefined) return "Ã¢â‚¬â€";

  if (typeof value === "object") {
    return JSON.stringify(value);
  }

  return String(value);
}

function RecordList({ records, emptyText }) {
  if (!Array.isArray(records) || records.length === 0) {
    return emptyText ? <p className="muted">{emptyText}</p> : null;
  }

  return (
    <div className="record-list">
      {records.map((record, index) => (
        <div className="record-item" key={index}>
          {Object.entries(record).map(([key, value]) => (
            <div className="record-field" key={key}>
              <span>{key.replaceAll("_", " ")}</span>
              <strong>{formatValue(value)}</strong>
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}

function CaseTable({ cases, onSelect }) {
  if (!cases.length) {
    return (
      <div className="empty-state">
        <FolderOpen size={30} />
        <h3>No assigned cases</h3>
        <p>Create a new investigation to get started.</p>
      </div>
    );
  }

  return (
    <div className="table-scroll">
      <table className="case-table">
        <thead>
          <tr>
            <th>CASE NUMBER</th>
            <th>CASE TITLE</th>
            <th>STATUS</th>
            <th></th>
          </tr>
        </thead>

        <tbody>
          {cases.map(item => (
            <tr key={item.id}>
              <td><strong>{item.case_number}</strong></td>
              <td>{item.title}</td>
              <td>
                <span className="table-status">{item.status}</span>
              </td>
              <td>
                <button
                  className="open-case-button"
                  onClick={() => onSelect(item)}
                >
                  Open <ArrowUpRight size={15} />
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default App;




