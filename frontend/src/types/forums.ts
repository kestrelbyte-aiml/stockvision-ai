import type { ExchangeCode } from "./markets";
import type { SentimentLabel } from "./phase4";

export type ForumCategory =
  | "GENERAL"
  | "NSE_BSE"
  | "US_MARKETS"
  | "FOREX"
  | "AI_STRATEGIES";

export interface ForumComment {
  id: string;
  post_id: string;
  user_id: string;
  author_name: string;
  content: string;
  created_at: string;
}

export interface ForumPost {
  id: string;
  user_id: string;
  author_name: string;
  category: ForumCategory;
  symbol: string | null;
  exchange: ExchangeCode | null;
  sentiment_bias: SentimentLabel;
  title: string;
  content: string;
  likes_count: number;
  liked_by_me: boolean;
  is_owner: boolean;
  comments_count: number;
  comments: ForumComment[];
  created_at: string;
  updated_at: string;
}
