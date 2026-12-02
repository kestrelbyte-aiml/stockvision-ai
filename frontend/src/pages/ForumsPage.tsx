import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import axios from "axios";
import {
  BarChart3,
  Heart,
  MessageSquare,
  MessageSquarePlus,
  Search,
  Send,
  Trash2,
} from "lucide-react";
import {
  createForumComment,
  createForumPost,
  deleteForumPost,
  fetchForumPosts,
  toggleForumLike,
} from "../services/api";
import type { ForumCategory, ForumPost } from "../types/forums";
import type { ExchangeCode } from "../types/markets";
import type { SentimentLabel } from "../types/phase4";

const CATEGORIES: { value: string; label: string }[] = [
  { value: "ALL", label: "All Topics" },
  { value: "NSE_BSE", label: "India (NSE / BSE)" },
  { value: "US_MARKETS", label: "US Stocks" },
  { value: "FOREX", label: "Forex" },
  { value: "AI_STRATEGIES", label: "AI & Indicators" },
  { value: "GENERAL", label: "General" },
];

export function ForumsPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  const [category, setCategory] = useState<string>("ALL");
  const [searchText, setSearchText] = useState<string>(
    searchParams.get("symbol")?.toUpperCase() || ""
  );
  const [posts, setPosts] = useState<ForumPost[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  // Composer state
  const [showComposer, setShowComposer] = useState<boolean>(
    Boolean(searchParams.get("symbol"))
  );
  const [title, setTitle] = useState<string>("");
  const [content, setContent] = useState<string>("");
  const [postCategory, setPostCategory] = useState<ForumCategory>("GENERAL");
  const [symbol, setSymbol] = useState<string>(
    searchParams.get("symbol")?.toUpperCase() || ""
  );
  const [exchange, setExchange] = useState<ExchangeCode>(
    (searchParams.get("exchange")?.toUpperCase() as ExchangeCode) || "NSE"
  );
  const [sentimentBias, setSentimentBias] = useState<SentimentLabel>("NEUTRAL");
  const [submitting, setSubmitting] = useState<boolean>(false);

  // Comment draft per post
  const [commentDrafts, setCommentDrafts] = useState<Record<string, string>>({});

  const loadPosts = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchForumPosts({
        category,
        q: searchText.trim() || undefined,
      });
      setPosts(data);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load community forums."
      );
    } finally {
      setLoading(false);
    }
  }, [category, searchText]);

  useEffect(() => {
    void loadPosts();
  }, [loadPosts]);

  const handleCreatePost = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const created = await createForumPost({
        title,
        content,
        category: postCategory,
        symbol: symbol.trim() || undefined,
        exchange: symbol.trim() ? exchange : undefined,
        sentiment_bias: sentimentBias,
      });
      setPosts((prev) => [created, ...prev]);
      setTitle("");
      setContent("");
      setShowComposer(false);
    } catch (err) {
      const msg =
        axios.isAxiosError(err) && typeof err.response?.data?.detail === "string"
          ? err.response.data.detail
          : "Could not publish forum thread.";
      setError(msg);
    } finally {
      setSubmitting(false);
    }
  };

  const handleLike = async (postId: string) => {
    const updated = await toggleForumLike(postId);
    setPosts((prev) => prev.map((p) => (p.id === postId ? updated : p)));
  };

  const handleAddComment = async (e: FormEvent, postId: string) => {
    e.preventDefault();
    const draft = (commentDrafts[postId] || "").trim();
    if (draft.length < 2) return;
    const updated = await createForumComment(postId, draft);
    setPosts((prev) => prev.map((p) => (p.id === postId ? updated : p)));
    setCommentDrafts((prev) => ({ ...prev, [postId]: "" }));
  };

  const handleDelete = async (postId: string) => {
    await deleteForumPost(postId);
    setPosts((prev) => prev.filter((p) => p.id !== postId));
  };

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight text-white flex items-center gap-2">
            <MessageSquare className="h-5 w-5 text-accentCyan" />
            Trader Community Forums
          </h2>
          <p className="text-sm text-slate-400 mt-1">
            Discuss NSE/BSE equities, US stocks, Forex pairs, and AI model
            setups with direct chart links.
          </p>
        </div>

        <button
          type="button"
          onClick={() => setShowComposer((v) => !v)}
          className="inline-flex items-center gap-2 rounded-lg bg-accentBlue hover:bg-blue-600 px-4 py-2 text-xs font-semibold text-white transition"
        >
          <MessageSquarePlus className="h-4 w-4" />
          {showComposer ? "Close Composer" : "New Discussion"}
        </button>
      </div>

      {/* Category & Search Bar */}
      <div className="rounded-xl bg-panel border border-borderSubtle p-4 space-y-3">
        <div className="flex flex-wrap gap-2">
          {CATEGORIES.map((cat) => (
            <button
              key={cat.value}
              type="button"
              onClick={() => setCategory(cat.value)}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                category === cat.value
                  ? "bg-accentBlue text-white"
                  : "bg-canvas hover:bg-elevated text-slate-300 border border-borderSubtle"
              }`}
            >
              {cat.label}
            </button>
          ))}
        </div>

        <div className="relative">
          <Search className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={searchText}
            onChange={(e) => setSearchText(e.target.value)}
            placeholder="Search discussions by ticker (RELIANCE, AAPL, USDINR) or keyword..."
            className="w-full rounded-lg bg-canvas border border-borderSubtle pl-9 pr-3 py-2 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-accentBlue"
          />
        </div>
      </div>

      {/* New Thread Composer */}
      {showComposer && (
        <form
          onSubmit={handleCreatePost}
          className="rounded-xl bg-panel border border-accentBlue/40 p-5 space-y-4"
        >
          <h3 className="text-sm font-semibold text-white">
            Start a Market Thread
          </h3>

          <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">
                Category
              </label>
              <select
                value={postCategory}
                onChange={(e) =>
                  setPostCategory(e.target.value as ForumCategory)
                }
                className="w-full rounded-lg bg-canvas border border-borderSubtle px-3 py-2 text-xs text-white"
              >
                <option value="GENERAL">General</option>
                <option value="NSE_BSE">India (NSE / BSE)</option>
                <option value="US_MARKETS">US Stocks</option>
                <option value="FOREX">Forex</option>
                <option value="AI_STRATEGIES">AI &amp; Indicators</option>
              </select>
            </div>

            <div>
              <label className="block text-[11px] text-slate-400 mb-1">
                Ticker Tag (Optional)
              </label>
              <input
                type="text"
                value={symbol}
                onChange={(e) => setSymbol(e.target.value.toUpperCase())}
                placeholder="e.g. RELIANCE, EURUSD"
                className="w-full rounded-lg bg-canvas border border-borderSubtle px-3 py-2 text-xs text-white font-mono"
              />
            </div>

            <div>
              <label className="block text-[11px] text-slate-400 mb-1">
                Exchange
              </label>
              <select
                value={exchange}
                onChange={(e) => setExchange(e.target.value as ExchangeCode)}
                className="w-full rounded-lg bg-canvas border border-borderSubtle px-3 py-2 text-xs text-white"
              >
                <option value="NSE">NSE</option>
                <option value="BSE">BSE</option>
                <option value="NASDAQ">NASDAQ</option>
                <option value="NYSE">NYSE</option>
                <option value="FOREX">FOREX</option>
              </select>
            </div>

            <div>
              <label className="block text-[11px] text-slate-400 mb-1">
                Market View
              </label>
              <select
                value={sentimentBias}
                onChange={(e) =>
                  setSentimentBias(e.target.value as SentimentLabel)
                }
                className="w-full rounded-lg bg-canvas border border-borderSubtle px-3 py-2 text-xs text-white"
              >
                <option value="BULLISH">BULLISH</option>
                <option value="NEUTRAL">NEUTRAL</option>
                <option value="BEARISH">BEARISH</option>
              </select>
            </div>
          </div>

          <input
            type="text"
            required
            minLength={3}
            maxLength={200}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Thread headline (e.g., NIFTY IT vs NASDAQ momentum outlook this week)"
            className="w-full rounded-lg bg-canvas border border-borderSubtle px-3.5 py-2 text-sm text-white placeholder-slate-500"
          />

          <textarea
            required
            minLength={5}
            maxLength={4000}
            rows={4}
            value={content}
            onChange={(e) => setContent(e.target.value)}
            placeholder="Share your technical analysis, macro view, or AI forecast observations..."
            className="w-full rounded-lg bg-canvas border border-borderSubtle px-3.5 py-2 text-xs text-white placeholder-slate-500"
          />

          <div className="flex justify-end">
            <button
              type="submit"
              disabled={submitting}
              className="rounded-lg bg-accentBlue hover:bg-blue-600 px-5 py-2 text-xs font-semibold text-white disabled:opacity-50"
            >
              {submitting ? "Publishing..." : "Publish Thread"}
            </button>
          </div>
        </form>
      )}

      {error && (
        <div className="rounded-xl bg-accentRose/10 border border-accentRose/30 p-3 text-xs text-rose-200">
          {error}
        </div>
      )}

      {/* Posts Feed */}
      {loading ? (
        <div className="rounded-xl bg-panel border border-borderSubtle p-8 text-center text-xs text-slate-400">
          Loading community threads...
        </div>
      ) : posts.length === 0 ? (
        <div className="rounded-xl bg-panel border border-dashed border-borderSubtle p-8 text-center text-xs text-slate-400">
          No threads match your filter yet. Click{" "}
          <strong className="text-slate-200">New Discussion</strong> above to
          start the first thread!
        </div>
      ) : (
        <div className="space-y-4">
          {posts.map((post) => (
            <div
              key={post.id}
              className="rounded-xl bg-panel border border-borderSubtle p-5 space-y-3"
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2 text-[11px] font-mono">
                    <span className="rounded bg-elevated px-2 py-0.5 text-slate-300 border border-borderSubtle">
                      {post.category}
                    </span>
                    <span
                      className={`rounded-full px-2 py-0.5 font-semibold ${
                        post.sentiment_bias === "BULLISH"
                          ? "bg-accentEmerald/15 text-accentEmerald"
                          : post.sentiment_bias === "BEARISH"
                            ? "bg-accentRose/15 text-accentRose"
                            : "bg-slate-800 text-slate-300"
                      }`}
                    >
                      {post.sentiment_bias}
                    </span>
                    {post.symbol && post.exchange && (
                      <button
                        type="button"
                        onClick={() =>
                          navigate(
                            `/markets?symbol=${encodeURIComponent(post.symbol!)}&exchange=${post.exchange}`
                          )
                        }
                        className="inline-flex items-center gap-1 rounded bg-accentBlue/15 hover:bg-accentBlue/25 text-accentBlue px-2 py-0.5"
                      >
                        <BarChart3 className="h-3 w-3" />
                        {post.symbol}.{post.exchange}
                      </button>
                    )}
                  </div>

                  <h3 className="text-base font-semibold text-white">
                    {post.title}
                  </h3>
                  <p className="text-[11px] text-slate-400 font-mono">
                    By {post.author_name} •{" "}
                    {new Date(post.created_at).toLocaleString()}
                  </p>
                </div>

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => void handleLike(post.id)}
                    className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs font-mono transition ${
                      post.liked_by_me
                        ? "bg-accentRose/15 border-accentRose/40 text-rose-200"
                        : "bg-canvas border-borderSubtle text-slate-300 hover:bg-elevated"
                    }`}
                  >
                    <Heart
                      className={`h-3.5 w-3.5 ${
                        post.liked_by_me ? "fill-accentRose text-accentRose" : ""
                      }`}
                    />
                    {post.likes_count}
                  </button>

                  {post.is_owner && (
                    <button
                      type="button"
                      onClick={() => void handleDelete(post.id)}
                      className="inline-flex items-center rounded-lg bg-accentRose/10 hover:bg-accentRose/20 text-accentRose p-1.5"
                      title="Delete your post"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  )}
                </div>
              </div>

              <p className="text-xs text-slate-300 leading-relaxed whitespace-pre-wrap">
                {post.content}
              </p>

              {/* Comments */}
              <div className="pt-3 border-t border-borderSubtle space-y-2.5">
                {post.comments.map((c) => (
                  <div
                    key={c.id}
                    className="rounded-lg bg-canvas border border-borderSubtle px-3 py-2 text-xs"
                  >
                    <div className="flex items-center justify-between text-[11px] font-mono text-slate-400 mb-1">
                      <span className="text-slate-200 font-semibold">
                        {c.author_name}
                      </span>
                      <span>{new Date(c.created_at).toLocaleString()}</span>
                    </div>
                    <p className="text-slate-300">{c.content}</p>
                  </div>
                ))}

                <form
                  onSubmit={(e) => void handleAddComment(e, post.id)}
                  className="flex gap-2"
                >
                  <input
                    type="text"
                    required
                    minLength={2}
                    value={commentDrafts[post.id] || ""}
                    onChange={(e) =>
                      setCommentDrafts((prev) => ({
                        ...prev,
                        [post.id]: e.target.value,
                      }))
                    }
                    placeholder="Write a reply..."
                    className="flex-1 rounded-lg bg-canvas border border-borderSubtle px-3 py-1.5 text-xs text-white placeholder-slate-500"
                  />
                  <button
                    type="submit"
                    className="inline-flex items-center gap-1 rounded-lg bg-elevated hover:bg-slate-800 border border-borderSubtle px-3 py-1.5 text-xs text-slate-200"
                  >
                    <Send className="h-3 w-3" />
                    Reply
                  </button>
                </form>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
