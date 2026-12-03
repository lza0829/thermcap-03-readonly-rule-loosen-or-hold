// 停写改规联调纸面：四格（改前停写阈、改后停写阈、改前档名、改后档名）。
// 同屏刷新靠这份纸面，不隔页靠记忆对拍。缺任一格即先红。
const KEY = "thermcap.paper.v1";

export function readPaper() {
  try {
    return JSON.parse(sessionStorage.getItem(KEY));
  } catch {
    return null;
  }
}

export function writePaper(patch) {
  const cur = readPaper() || {};
  const next = { ...cur, ...patch, at: new Date().toISOString() };
  sessionStorage.setItem(KEY, JSON.stringify(next));
  return next;
}

export function resetPaper() {
  sessionStorage.removeItem(KEY);
  return null;
}

export const CELLS = [
  ["改前停写阈", "beforeStop"],
  ["改后停写阈", "afterStop"],
  ["改前档名", "beforeTier"],
  ["改后档名", "afterTier"],
];

export function missingCells(paper) {
  if (!paper) return CELLS.map(([label]) => label);
  return CELLS.filter(([, key]) => paper[key] === undefined || paper[key] === null || paper[key] === "").map(
    ([label]) => label
  );
}
