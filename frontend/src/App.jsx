import React, { useState, useEffect } from 'react';

// Custom Inline SVG Icons for premium and clean UI
const AlertIcon = () => (
  <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
  </svg>
);

const CheckIcon = () => (
  <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z" />
  </svg>
);

const BlockIcon = () => (
  <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M18.364 18.364A9 9 0 005.636 5.636m12.728 12.728A9 9 0 015.636 5.636m12.728 12.728L5.636 5.636" />
  </svg>
);

const SearchIcon = () => (
  <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
  </svg>
);

const PaperclipIcon = () => (
  <svg className="w-4 h-4 mr-1 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M15.172 7l-6.586 6.586a2 2 0 102.828 2.828l6.414-6.586a4 4 0 00-5.656-5.656l-6.415 6.585a6 6 0 108.486 8.486L20.5 13" />
  </svg>
);

const UserIcon = () => (
  <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
  </svg>
);

const RefreshIcon = () => (
  <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 1121.21 7.89M9 11l3 3L22 4" />
  </svg>
);

function App() {
  const [activeTab, setActiveTab] = useState('quarantine');
  const [emails, setEmails] = useState([]);
  const [filteredEmails, setFilteredEmails] = useState([]);
  const [adUsers, setAdUsers] = useState([]);
  
  // Filtering and search states
  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] = useState('ALL');
  
  // Detail Modal state
  const [selectedEmail, setSelectedEmail] = useState(null);
  const [emailDetails, setEmailDetails] = useState(null);
  const [loadingDetails, setLoadingDetails] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  
  // AD Form state
  const [adForm, setAdForm] = useState({ name: '', email: '', manager_email: '' });
  const [notification, setNotification] = useState(null);

  // Auto-fill query parameter if loaded from a direct email notification link
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const emailId = params.get('id');
    if (emailId) {
      handleOpenDetails(emailId);
    }
  }, []);

  // Fetch initial data
  const fetchData = async () => {
    try {
      // Fetch quarantine emails
      const resEmails = await fetch('/api/quarantine');
      if (resEmails.ok) {
        const data = await resEmails.json();
        setEmails(data);
      }
      
      // Fetch AD Users
      const resUsers = await fetch('/api/users');
      if (resUsers.ok) {
        const data = await resUsers.json();
        setAdUsers(data);
      }
    } catch (err) {
      console.error("Failed to fetch API data:", err);
      showNotification("Could not connect to the backend API.", "error");
    }
  };

  useEffect(() => {
    fetchData();
    // Poll every 10 seconds for real-time alerts
    const interval = setInterval(fetchData, 10000);
    return () => clearInterval(interval);
  }, []);

  // Filter logic
  useEffect(() => {
    let result = emails;
    
    if (statusFilter !== 'ALL') {
      result = result.filter(e => e.status === statusFilter);
    }
    
    if (searchTerm) {
      const term = searchTerm.toLowerCase();
      result = result.filter(e => 
        e.sender.toLowerCase().includes(term) ||
        e.recipients.toLowerCase().includes(term) ||
        (e.subject && e.subject.toLowerCase().includes(term))
      );
    }
    
    setFilteredEmails(result);
  }, [emails, searchTerm, statusFilter]);

  const showNotification = (message, type = 'success') => {
    setNotification({ message, type });
    setTimeout(() => setNotification(null), 5000);
  };

  const handleOpenDetails = async (id) => {
    setLoadingDetails(true);
    setSelectedEmail(id);
    setModalOpen(true);
    try {
      const res = await fetch(`/api/quarantine/${id}`);
      if (res.ok) {
        const data = await res.json();
        setEmailDetails(data);
      } else {
        showNotification("Failed to fetch email details", "error");
        setModalOpen(false);
      }
    } catch (err) {
      console.error(err);
      showNotification("Error loading email details", "error");
      setModalOpen(false);
    } finally {
      setLoadingDetails(false);
    }
  };

  const handleApprove = async (id) => {
    try {
      const res = await fetch(`/api/quarantine/${id}/approve`, { method: 'POST' });
      const data = await res.json();
      if (res.ok) {
        showNotification("Email approved and delivered to recipient.");
        fetchData();
        if (modalOpen && emailDetails?.id === id) {
          setModalOpen(false);
        }
      } else {
        showNotification(data.detail || "Approval failed", "error");
      }
    } catch (err) {
      console.error(err);
      showNotification("Connection error during approval", "error");
    }
  };

  const handleReject = async (id) => {
    try {
      const res = await fetch(`/api/quarantine/${id}/reject`, { method: 'POST' });
      const data = await res.json();
      if (res.ok) {
        showNotification("Email rejected and blocked from delivery.", "info");
        fetchData();
        if (modalOpen && emailDetails?.id === id) {
          setModalOpen(false);
        }
      } else {
        showNotification(data.detail || "Rejection failed", "error");
      }
    } catch (err) {
      console.error(err);
      showNotification("Connection error during rejection", "error");
    }
  };

  const handleAdSubmit = async (e) => {
    e.preventDefault();
    if (!adForm.name || !adForm.email) {
      showNotification("Please fill in Name and Email fields", "error");
      return;
    }
    try {
      const res = await fetch('/api/users', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(adForm)
      });
      if (res.ok) {
        showNotification("Active Directory database updated successfully.");
        setAdForm({ name: '', email: '', manager_email: '' });
        fetchData();
      } else {
        showNotification("Failed to update user", "error");
      }
    } catch (err) {
      console.error(err);
      showNotification("Connection error saving user", "error");
    }
  };

  // Helper to render body text with highlighted PII snippets
  const renderHighlightedBody = (bodyText, detectedPii) => {
    if (!bodyText) return <span className="text-slate-400 italic">No message body content</span>;
    if (!detectedPii || detectedPii.length === 0) return <span>{bodyText}</span>;

    // Simple replacement of sensitive texts (masking or coloring matches)
    // To make it look extremely premium, we extract snippets and highlight parts.
    // Let's replace target substrings. We can build a regex out of the snippets or terms.
    let text = bodyText;
    
    // We try to clean and highlight portions
    // For simple highlighting, let's clean any markdown-like characters
    // Let's highlight terms from the snippets
    const itemsToHighlight = detectedPii.map(p => {
      // Extract the actual word if possible by stripping trailing/leading ...
      let cleanSnippet = p.snippet.replace(/^\.\.\.|\.\.\.$/g, '').trim();
      return cleanSnippet;
    }).filter(s => s.length > 3); // avoid short words highlighting everything

    if (itemsToHighlight.length === 0) {
      return <span>{bodyText}</span>;
    }

    // Sort longest first to avoid nested replacement issues
    itemsToHighlight.sort((a, b) => b.length - a.length);

    // Escape regex characters
    const escapedTerms = itemsToHighlight.map(t => t.replace(/[-\/\\^$*+?.()|[\]{}]/g, '\\$&'));
    const regex = new RegExp(`(${escapedTerms.join('|')})`, 'gi');

    const parts = text.split(regex);
    return (
      <span>
        {parts.map((part, i) => {
          const isMatch = itemsToHighlight.some(t => t.toLowerCase() === part.toLowerCase());
          return isMatch ? (
            <span key={i} className="bg-red-500/20 text-red-300 border border-red-500/30 px-1 rounded font-semibold cursor-help" title="Confidential data flag">
              {part}
            </span>
          ) : (
            part
          );
        })}
      </span>
    );
  };

  // Counts for summary cards
  const countPending = emails.filter(e => e.status === 'PENDING').length;
  const countApproved = emails.filter(e => e.status === 'APPROVED').length;
  const countRejected = emails.filter(e => e.status === 'REJECTED').length;

  return (
    <div className="min-h-screen flex flex-col p-4 md:p-8 max-w-7xl mx-auto">
      {/* Toast Notification */}
      {notification && (
        <div className={`fixed top-4 right-4 z-50 flex items-center gap-3 px-4 py-3 rounded-lg border shadow-xl transition-all duration-300 transform translate-y-0 ${
          notification.type === 'error' ? 'bg-red-950/90 border-red-500 text-red-200' :
          notification.type === 'info' ? 'bg-blue-950/90 border-blue-500 text-blue-200' :
          'bg-emerald-950/90 border-emerald-500 text-emerald-200'
        }`}>
          {notification.type === 'error' ? <BlockIcon /> : <CheckIcon />}
          <span className="text-sm font-medium">{notification.message}</span>
        </div>
      )}

      {/* Header */}
      <header className="flex flex-col md:flex-row md:items-center justify-between gap-4 mb-8 pb-6 border-b border-slate-800">
        <div className="flex items-center gap-3">
          <div className="bg-gradient-to-tr from-indigo-500 to-rose-500 p-2.5 rounded-xl shadow-lg shadow-indigo-500/20">
            <svg className="w-8 h-8 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.5" d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z" />
            </svg>
          </div>
          <div>
            <h1 className="text-2xl font-extrabold tracking-tight bg-gradient-to-r from-white via-indigo-200 to-indigo-400 bg-clip-text text-transparent">
              DLP GATEKEEPER
            </h1>
            <p className="text-xs text-slate-400 font-medium">SMTP Proxy & Manager Approval Workflow Dashboard</p>
          </div>
        </div>

        {/* Tab Controls */}
        <div className="flex items-center gap-3">
          <div className="bg-slate-900/60 p-1.5 rounded-xl border border-slate-800 flex">
            <button
              onClick={() => setActiveTab('quarantine')}
              className={`px-4 py-2 rounded-lg text-sm font-semibold transition-all ${
                activeTab === 'quarantine' 
                  ? 'bg-indigo-600 text-white shadow-md shadow-indigo-600/10' 
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              Quarantine Log
            </button>
            <button
              onClick={() => setActiveTab('ad')}
              className={`px-4 py-2 rounded-lg text-sm font-semibold transition-all ${
                activeTab === 'ad' 
                  ? 'bg-indigo-600 text-white shadow-md shadow-indigo-600/10' 
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              Dummy AD Hierarchy
            </button>
          </div>

          <button 
            onClick={fetchData}
            className="p-2.5 rounded-xl bg-slate-900/40 border border-slate-800 hover:bg-slate-800 text-slate-400 hover:text-white transition-all"
            title="Refresh Data"
          >
            <RefreshIcon />
          </button>
        </div>
      </header>

      {/* Main Content Area */}
      {activeTab === 'quarantine' && (
        <main className="flex-1 flex flex-col gap-6 animate-fadeIn">
          {/* Metrics summary cards */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-slate-900/40 border border-slate-800/80 p-5 rounded-2xl backdrop-blur-md">
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs text-slate-400 font-semibold uppercase tracking-wider">Pending Review</span>
                <span className="p-1.5 rounded-lg bg-amber-500/10 text-amber-400"><AlertIcon /></span>
              </div>
              <div className="text-3xl font-bold text-white">{countPending}</div>
              <div className="text-[10px] text-amber-500/80 mt-1 font-semibold">Requires Manager Action</div>
            </div>

            <div className="bg-slate-900/40 border border-slate-800/80 p-5 rounded-2xl backdrop-blur-md">
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs text-slate-400 font-semibold uppercase tracking-wider">Approved & Sent</span>
                <span className="p-1.5 rounded-lg bg-emerald-500/10 text-emerald-400"><CheckIcon /></span>
              </div>
              <div className="text-3xl font-bold text-white">{countApproved}</div>
              <div className="text-[10px] text-emerald-500/80 mt-1 font-semibold">Released to Exchange</div>
            </div>

            <div className="bg-slate-900/40 border border-slate-800/80 p-5 rounded-2xl backdrop-blur-md">
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs text-slate-400 font-semibold uppercase tracking-wider">Blocked & Rejected</span>
                <span className="p-1.5 rounded-lg bg-rose-500/10 text-rose-400"><BlockIcon /></span>
              </div>
              <div className="text-3xl font-bold text-white">{countRejected}</div>
              <div className="text-[10px] text-rose-500/80 mt-1 font-semibold">Permanently Blocked</div>
            </div>

            <div className="bg-slate-900/40 border border-slate-800/80 p-5 rounded-2xl backdrop-blur-md">
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs text-slate-400 font-semibold uppercase tracking-wider">Total Scanned</span>
                <span className="p-1.5 rounded-lg bg-indigo-500/10 text-indigo-400">
                  <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M3 19v-8.93a2 2 0 01.89-1.664l8-4.666a2 2 0 012.22 0l8 4.666A2 2 0 0121 10.07V19M3 19a2 2 0 002 2h14a2 2 0 002-2M3 19l6.75-4.5M21 19l-6.75-4.5M3 10l6.75 4.5M21 10l-6.75 4.5m0 0l-2.25-1.5a2 2 0 00-2.22 0l-2.25 1.5" />
                  </svg>
                </span>
              </div>
              <div className="text-3xl font-bold text-white">{emails.length}</div>
              <div className="text-[10px] text-indigo-400/80 mt-1 font-semibold">Proxy intercepted records</div>
            </div>
          </div>

          {/* Table list and Search panel */}
          <div className="bg-slate-950/80 border border-slate-800 rounded-3xl overflow-hidden flex-1 flex flex-col shadow-xl">
            {/* Filter controls */}
            <div className="p-4 md:p-6 border-b border-slate-800 flex flex-col md:flex-row md:items-center justify-between gap-4">
              {/* Pills filters */}
              <div className="flex flex-wrap gap-2">
                {['ALL', 'PENDING', 'APPROVED', 'REJECTED'].map(f => (
                  <button
                    key={f}
                    onClick={() => setStatusFilter(f)}
                    className={`px-3 py-1.5 rounded-xl text-xs font-bold transition-all ${
                      statusFilter === f 
                        ? 'bg-slate-800 text-white border border-slate-700' 
                        : 'bg-transparent text-slate-400 border border-transparent hover:text-slate-200'
                    }`}
                  >
                    {f.charAt(0) + f.slice(1).toLowerCase()}
                  </button>
                ))}
              </div>

              {/* Search Box */}
              <div className="relative max-w-sm w-full">
                <span className="absolute inset-y-0 left-0 pl-3.5 flex items-center pointer-events-none text-slate-500">
                  <SearchIcon />
                </span>
                <input
                  type="text"
                  placeholder="Search sender, subject..."
                  value={searchTerm}
                  onChange={e => setSearchTerm(e.target.value)}
                  className="w-full bg-slate-900 border border-slate-800 rounded-xl py-2 pl-10 pr-4 text-sm text-slate-200 placeholder-slate-500 focus:outline-none focus:border-indigo-500 transition-all"
                />
              </div>
            </div>

            {/* List */}
            <div className="overflow-x-auto flex-1">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-slate-800 bg-slate-900/30 text-xs font-bold uppercase tracking-wider text-slate-400">
                    <th className="py-4 px-6">Sender</th>
                    <th className="py-4 px-6">Recipients</th>
                    <th className="py-4 px-6">Subject</th>
                    <th className="py-4 px-6">Trigger Reason</th>
                    <th className="py-4 px-6">Date</th>
                    <th className="py-4 px-6">Status</th>
                    <th className="py-4 px-6 text-center">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/40 text-sm text-slate-300">
                  {filteredEmails.length === 0 ? (
                    <tr>
                      <td colSpan="7" className="py-12 text-center text-slate-500 font-medium">
                        No quarantined emails match the active filters.
                      </td>
                    </tr>
                  ) : (
                    filteredEmails.map(e => (
                      <tr key={e.id} className="hover:bg-slate-900/20 transition-all group">
                        <td className="py-4 px-6 font-semibold text-white">{e.sender}</td>
                        <td className="py-4 px-6 text-slate-400 max-w-xs truncate" title={e.recipients}>
                          {e.recipients}
                        </td>
                        <td className="py-4 px-6 max-w-xs truncate font-medium text-slate-200">
                          {e.subject || <span className="text-slate-600 italic">(No Subject)</span>}
                        </td>
                        <td className="py-4 px-6">
                          <span className="inline-block bg-red-950/40 text-red-400 text-xs font-bold px-2 py-1 rounded-lg border border-red-500/10">
                            {e.detected_pii_count} violations detected
                          </span>
                        </td>
                        <td className="py-4 px-6 text-xs text-slate-400">
                          {new Date(e.created_at).toLocaleString()}
                        </td>
                        <td className="py-4 px-6">
                          <span className={`inline-block px-2.5 py-1 rounded-full text-xs font-bold border shadow-sm ${
                            e.status === 'PENDING' ? 'bg-amber-950/30 border-amber-500/30 text-amber-400' :
                            e.status === 'APPROVED' ? 'bg-emerald-950/30 border-emerald-500/30 text-emerald-400' :
                            'bg-rose-950/30 border-rose-500/30 text-rose-400'
                          }`}>
                            {e.status}
                          </span>
                        </td>
                        <td className="py-4 px-6 text-center">
                          <div className="flex items-center justify-center gap-2">
                            <button
                              onClick={() => handleOpenDetails(e.id)}
                              className="px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-800 text-slate-300 hover:text-white hover:bg-slate-800 transition-all text-xs font-bold"
                            >
                              Review
                            </button>
                            {e.status === 'PENDING' && (
                              <>
                                <button
                                  onClick={() => handleApprove(e.id)}
                                  className="p-1.5 rounded-lg bg-emerald-600/15 border border-emerald-500/20 text-emerald-400 hover:bg-emerald-600 hover:text-white transition-all"
                                  title="Approve & Send"
                                >
                                  <CheckIcon />
                                </button>
                                <button
                                  onClick={() => handleReject(e.id)}
                                  className="p-1.5 rounded-lg bg-rose-600/15 border border-rose-500/20 text-rose-400 hover:bg-rose-600 hover:text-white transition-all"
                                  title="Reject & Block"
                                >
                                  <BlockIcon />
                                </button>
                              </>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </main>
      )}

      {activeTab === 'ad' && (
        <main className="flex-1 grid grid-cols-1 lg:grid-cols-3 gap-6 animate-fadeIn">
          {/* Register user form */}
          <div className="bg-slate-950/80 border border-slate-800 p-6 rounded-3xl shadow-xl backdrop-blur-md h-fit">
            <h2 className="text-lg font-bold text-white mb-4">Add or Update AD Member</h2>
            <form onSubmit={handleAdSubmit} className="flex flex-col gap-4">
              <div>
                <label className="block text-xs font-bold uppercase tracking-wider text-slate-400 mb-1.5">Full Name</label>
                <input
                  type="text"
                  placeholder="e.g. Alice Smith"
                  value={adForm.name}
                  onChange={e => setAdForm({...adForm, name: e.target.value})}
                  className="w-full bg-slate-900 border border-slate-800 rounded-xl px-4 py-2 text-sm text-slate-200 focus:outline-none focus:border-indigo-500 transition-all"
                />
              </div>

              <div>
                <label className="block text-xs font-bold uppercase tracking-wider text-slate-400 mb-1.5">Email Address</label>
                <input
                  type="email"
                  placeholder="e.g. alice@company.com"
                  value={adForm.email}
                  onChange={e => setAdForm({...adForm, email: e.target.value})}
                  className="w-full bg-slate-900 border border-slate-800 rounded-xl px-4 py-2 text-sm text-slate-200 focus:outline-none focus:border-indigo-500 transition-all"
                />
              </div>

              <div>
                <label className="block text-xs font-bold uppercase tracking-wider text-slate-400 mb-1.5">Manager Email</label>
                <select
                  value={adForm.manager_email}
                  onChange={e => setAdForm({...adForm, manager_email: e.target.value})}
                  className="w-full bg-slate-900 border border-slate-800 rounded-xl px-4 py-2 text-sm text-slate-200 focus:outline-none focus:border-indigo-500 transition-all"
                >
                  <option value="">No Manager (Root Admin)</option>
                  {adUsers.map(u => (
                    <option key={u.email} value={u.email}>{u.name} ({u.email})</option>
                  ))}
                </select>
              </div>

              <button
                type="submit"
                className="w-full bg-gradient-to-r from-indigo-600 to-indigo-700 text-white font-bold rounded-xl py-2.5 hover:from-indigo-500 hover:to-indigo-600 transition-all text-sm mt-2 shadow-lg shadow-indigo-600/10"
              >
                Save Member Details
              </button>
            </form>
          </div>

          {/* Directory visual list */}
          <div className="bg-slate-950/80 border border-slate-800 p-6 rounded-3xl shadow-xl backdrop-blur-md lg:col-span-2 flex flex-col">
            <h2 className="text-lg font-bold text-white mb-2">Dummy AD Hierarchy Tree</h2>
            <p className="text-xs text-slate-400 mb-6 font-medium">Define manager relationships here to check proxy quarantine routing dynamically.</p>

            <div className="flex-1 flex flex-col gap-3 max-h-[500px] overflow-y-auto pr-2">
              {adUsers.length === 0 ? (
                <div className="text-center py-12 text-slate-500 font-medium">
                  No directory users registered yet. Seed default users via config.ini or add them here.
                </div>
              ) : (
                adUsers.map(u => {
                  const manager = adUsers.find(m => m.email === u.manager_email);
                  return (
                    <div key={u.email} className="bg-slate-900/40 border border-slate-800/80 p-4 rounded-xl flex items-center justify-between group hover:border-slate-700 transition-all">
                      <div className="flex items-center gap-3">
                        <div className="p-2 rounded-lg bg-indigo-500/10 text-indigo-400">
                          <UserIcon />
                        </div>
                        <div>
                          <div className="font-semibold text-white text-sm">{u.name}</div>
                          <div className="text-[11px] text-slate-400">{u.email}</div>
                        </div>
                      </div>
                      
                      <div className="flex items-center gap-2 text-xs">
                        {manager ? (
                          <div className="flex flex-col items-end">
                            <div className="text-slate-500 text-[10px] uppercase font-bold tracking-wider">Reports to</div>
                            <div className="text-indigo-300 font-medium">{manager.name}</div>
                          </div>
                        ) : (
                          <span className="text-slate-500 italic bg-slate-900 border border-slate-800/60 px-2 py-0.5 rounded-lg text-[10px] font-semibold uppercase tracking-wider">Root Executive</span>
                        )}
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          </div>
        </main>
      )}

      {/* Details Modal */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-slate-950 border border-slate-800 rounded-3xl w-full max-w-4xl max-h-[90vh] overflow-hidden flex flex-col shadow-2xl animate-scaleUp">
            
            {/* Modal Header */}
            <div className="p-6 border-b border-slate-800 bg-slate-900/20 flex items-center justify-between">
              <div>
                <h3 className="text-lg font-bold text-white">Quarantine Security Audit</h3>
                <p className="text-xs text-slate-400 mt-1">Review flagged PII variables and release/block parameters</p>
              </div>
              <button
                onClick={() => setModalOpen(false)}
                className="text-slate-400 hover:text-white bg-slate-900 p-1.5 rounded-xl border border-slate-800 hover:bg-slate-800 transition-all"
              >
                <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            </div>

            {loadingDetails || !emailDetails ? (
              <div className="p-12 text-center text-slate-400 flex flex-col items-center justify-center gap-3">
                <svg className="animate-spin h-6 w-6 text-indigo-500" fill="none" viewBox="0 0 24 24">
                  <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                  <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
                </svg>
                <span className="text-sm font-semibold">Parsing raw email payload...</span>
              </div>
            ) : (
              /* Modal Content split */
              <div className="flex-1 overflow-y-auto p-6 grid grid-cols-1 md:grid-cols-2 gap-6">
                
                {/* Left side: DLP and metadata */}
                <div className="flex flex-col gap-6">
                  <div className="bg-slate-900/40 border border-slate-800/80 p-4 rounded-2xl flex flex-col gap-3">
                    <h4 className="text-xs font-bold uppercase tracking-wider text-indigo-400">Metadata Parameters</h4>
                    <div className="grid grid-cols-3 gap-y-2 text-xs">
                      <div className="text-slate-500 font-medium">From</div>
                      <div className="col-span-2 text-white font-semibold">{emailDetails.sender}</div>
                      
                      <div className="text-slate-500 font-medium">To</div>
                      <div className="col-span-2 text-white/90 break-words">{emailDetails.recipients}</div>

                      <div className="text-slate-500 font-medium">Date</div>
                      <div className="col-span-2 text-slate-400">{new Date(emailDetails.created_at).toLocaleString()}</div>

                      <div className="text-slate-500 font-medium">Auditor</div>
                      <div className="col-span-2 text-amber-300 font-medium">
                        {emailDetails.manager_email ? `${emailDetails.manager_email} (Manager)` : "System Security Admin"}
                      </div>

                      <div className="text-slate-500 font-medium">Status</div>
                      <div className="col-span-2">
                        <span className={`inline-block px-2 py-0.5 rounded text-[10px] font-bold ${
                          emailDetails.status === 'PENDING' ? 'bg-amber-950/30 text-amber-400 border border-amber-500/20' :
                          emailDetails.status === 'APPROVED' ? 'bg-emerald-950/30 text-emerald-400 border border-emerald-500/20' :
                          'bg-rose-950/30 text-rose-400 border border-rose-500/20'
                        }`}>
                          {emailDetails.status}
                        </span>
                      </div>
                    </div>
                  </div>

                  {/* Flagged PII items list */}
                  <div className="flex flex-col gap-3">
                    <h4 className="text-xs font-bold uppercase tracking-wider text-rose-400">PII Violations Detected ({emailDetails.detected_pii.length})</h4>
                    <div className="flex flex-col gap-2 max-h-[250px] overflow-y-auto pr-1">
                      {emailDetails.detected_pii.map((pii, index) => (
                        <div key={index} className="bg-rose-950/15 border border-rose-500/10 p-3 rounded-xl flex flex-col gap-1.5">
                          <div className="flex items-center justify-between">
                            <span className="text-xs font-bold text-rose-400 uppercase tracking-wider bg-rose-500/10 px-2 py-0.5 rounded">
                              {pii.entity_type}
                            </span>
                            <span className="text-[10px] text-slate-500 font-medium">Source: {pii.source}</span>
                          </div>
                          <p className="text-xs font-mono text-slate-300 bg-slate-950/60 p-2 rounded border border-slate-900 break-words">
                            {pii.snippet}
                          </p>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>

                {/* Right side: Email content view with highlights */}
                <div className="flex flex-col gap-6">
                  {/* Email body preview panel */}
                  <div className="bg-slate-900/40 border border-slate-800/80 p-4 rounded-2xl flex flex-col gap-3 flex-1 min-h-[300px]">
                    <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400">Message Body Content</h4>
                    <div className="text-sm font-semibold text-white border-b border-slate-800 pb-2">
                      Subject: {emailDetails.subject || <span className="text-slate-500 italic">(No Subject)</span>}
                    </div>
                    <div className="text-xs text-slate-300 flex-1 overflow-y-auto whitespace-pre-line font-sans leading-relaxed pr-1 max-h-[250px]">
                      {renderHighlightedBody(emailDetails.body, emailDetails.detected_pii)}
                    </div>
                  </div>

                  {/* Attachments panel */}
                  {emailDetails.attachments && emailDetails.attachments.length > 0 && (
                    <div className="bg-slate-900/40 border border-slate-800/80 p-4 rounded-2xl flex flex-col gap-2.5">
                      <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400">Scanned Attachments ({emailDetails.attachments.length})</h4>
                      <div className="flex flex-col gap-1.5 max-h-[120px] overflow-y-auto pr-1">
                        {emailDetails.attachments.map((att, idx) => {
                          const hasPii = emailDetails.detected_pii.some(p => p.source.includes(att.filename));
                          return (
                            <div key={idx} className="flex items-center justify-between bg-slate-950/50 p-2 rounded-lg border border-slate-800/80">
                              <span className="text-xs text-slate-300 flex items-center truncate">
                                <PaperclipIcon /> {att.filename}
                              </span>
                              <div className="flex items-center gap-2 text-[10px]">
                                <span className="text-slate-500 font-medium">({(att.size / 1024).toFixed(1)} KB)</span>
                                {hasPii ? (
                                  <span className="text-rose-400 font-bold bg-rose-500/10 px-1.5 py-0.5 rounded border border-rose-500/20">Flagged</span>
                                ) : (
                                  <span className="text-emerald-400 font-bold bg-emerald-500/10 px-1.5 py-0.5 rounded border border-emerald-500/20">Clean</span>
                                )}
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  )}
                </div>

              </div>
            )}

            {/* Modal Footer Controls */}
            <div className="p-6 border-t border-slate-800 bg-slate-900/10 flex items-center justify-between gap-4">
              <button
                onClick={() => setModalOpen(false)}
                className="px-4 py-2 text-xs font-bold rounded-xl text-slate-400 hover:text-slate-200 bg-slate-900 border border-slate-800 hover:bg-slate-800 transition-all"
              >
                Close Audit
              </button>

              {emailDetails && emailDetails.status === 'PENDING' && (
                <div className="flex items-center gap-3">
                  <button
                    onClick={() => handleReject(emailDetails.id)}
                    className="flex items-center gap-2 px-4 py-2.5 bg-rose-600 hover:bg-rose-500 text-white text-xs font-bold rounded-xl shadow-lg shadow-rose-600/10 transition-all"
                  >
                    <BlockIcon /> Reject & Block Mail
                  </button>
                  <button
                    onClick={() => handleApprove(emailDetails.id)}
                    className="flex items-center gap-2 px-4 py-2.5 bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold rounded-xl shadow-lg shadow-emerald-600/10 transition-all"
                  >
                    <CheckIcon /> Approve & Release Mail
                  </button>
                </div>
              )}
            </div>

          </div>
        </div>
      )}
    </div>
  );
}

export default App;
