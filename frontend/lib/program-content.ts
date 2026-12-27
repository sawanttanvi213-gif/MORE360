/**
 * Sample program material, written for this demonstration. MORE's own show ideas and survey questions are not in this repository.
 * No real answers, groups, attendance or registrations are used, not even as totals. Every answer below is invented and labelled as sample data on the page.
 */
export const RISE = [
  { word: "Discover", text: "Introduce young people to new places and careers." },
  { word: "Tell", text: "Share stories from the programs in their own voice." },
  { word: "Teach", text: "Show one practical skill in every episode." },
  { word: "Invite", text: "Give viewers a way to join in." },
];

export const SHOW_IDEAS = [
  { name: "A Day at Work", text: "Follow someone through a working day in their job.", note: "Film where they work, with permission." },
  { name: "Five-Minute Skill", text: "One useful skill, explained from start to finish.", note: "Short enough for every channel." },
  { name: "Neighborhood Notes", text: "A look at a place the community uses.", note: "Needs a location plan." },
  { name: "Ask a Professional", text: "A guest answers three questions about their work.", note: "Prepare the questions in advance." },
  { name: "Build It", text: "A small team makes something in an afternoon.", note: "Needs materials and a room." },
  { name: "First Business", text: "The first steps of a small business idea.", note: "Not financial advice." },
  { name: "Behind the Camera", text: "How an episode is planned, filmed and edited.", note: "Can use footage that already exists." },
  { name: "Book to Screen", text: "A short review of a book or film.", note: "Check the rules on using clips." },
];

export const FIELD_TRIPS = ["Science museum", "Art gallery", "Technology center", "Team challenge course", "Nature reserve", "History museum", "Print workshop", "Architecture tour"];
export const TRIP_RATINGS = ["Excellent", "Very good", "Good", "It was okay", "Did not enjoy it", "Did not attend"];
export const TRIP_QUESTIONS = ["What is one thing you learned?", "Which trip would you recommend to a friend, and why?", "What should be different next time?"];
export const OTHER_QUESTIONS = [
  { topic: "Planning", asks: "How prepared they felt, from 1 to 5" },
  { topic: "Workshops", asks: "How useful each workshop was, from 1 to 5" },
  { topic: "Teamwork", asks: "How well their team worked together" },
  { topic: "Looking back", asks: "What they would tell someone who joins next" },
];

/** Invented answers from 24 people who do not exist. The counts follow the order of TRIP_RATINGS. */
export const SAMPLE_ANSWERS = 24;
export const SAMPLE_TRIPS: Record<string, number[]> = {
  "Science museum": [8, 7, 4, 2, 0, 3],
  "Art gallery": [4, 6, 6, 4, 2, 2],
  "Technology center": [7, 8, 4, 1, 0, 4],
  "Team challenge course": [15, 5, 1, 0, 0, 3],
  "Nature reserve": [6, 8, 5, 2, 1, 2],
  "History museum": [5, 7, 6, 3, 1, 2],
  "Print workshop": [9, 6, 3, 2, 0, 4],
  "Architecture tour": [3, 6, 7, 4, 1, 3],
};
export const SAMPLE_INTERESTS = [
  { name: "Photography", value: 7 }, { name: "Podcasting", value: 6 }, { name: "Engineering", value: 4 },
  { name: "Painting and drawing", value: 3 }, { name: "Coding", value: 2 }, { name: "Writing", value: 2 },
];

/** Counts for one trip as people who went and the share of them who rated it very good or excellent. */
export function tripResult(counts: number[]) {
  const went = counts.slice(0, 5).reduce((n, c) => n + c, 0);
  return { went, liked: went ? ((counts[0] + counts[1]) / went) * 100 : null };
}
