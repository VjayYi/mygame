using System;
using System.Collections.Generic;
using System.Linq;

namespace ProbabilityEdge.Core.Assembly
{
    // 拼装实验的纯逻辑：格子、形状变换、放置校验、像素边缘距离场、接口件位置。不依赖 Unity。
    public struct Cell : IEquatable<Cell>
    {
        public readonly int R;
        public readonly int C;

        public Cell(int r, int c)
        {
            R = r;
            C = c;
        }

        public bool Equals(Cell o)
        {
            return R == o.R && C == o.C;
        }

        public override bool Equals(object o)
        {
            return o is Cell && Equals((Cell)o);
        }

        public override int GetHashCode()
        {
            return R * 1000003 ^ C;
        }

        public static bool operator ==(Cell a, Cell b)
        {
            return a.Equals(b);
        }

        public static bool operator !=(Cell a, Cell b)
        {
            return !a.Equals(b);
        }

        public override string ToString()
        {
            return R + "," + C;
        }
    }

    public static class Shape
    {
        // 解析 "r,c r,c ..."，并归一化到左上角为 (0,0)，按行列排序
        public static List<Cell> Parse(string s)
        {
            var list = new List<Cell>();
            foreach (var tok in s.Split(new[] { ' ' }, StringSplitOptions.RemoveEmptyEntries))
            {
                var p = tok.Split(',');
                list.Add(new Cell(int.Parse(p[0]), int.Parse(p[1])));
            }
            return Normalize(list);
        }

        public static List<Cell> Normalize(IList<Cell> cells)
        {
            if (cells.Count == 0) return new List<Cell>();
            int mr = cells.Min(c => c.R);
            int mc = cells.Min(c => c.C);
            return cells.Select(c => new Cell(c.R - mr, c.C - mc)).OrderBy(c => c.R).ThenBy(c => c.C).ToList();
        }

        // 与 Python gsim_grid.transform 一致：先镜像（列取反），再旋转 rot 次 (r,c)->(c,-r)
        public static List<Cell> Transform(IList<Cell> cells, int rot, bool mirror)
        {
            var cur = cells.Select(c => new Cell(c.R, mirror ? -c.C : c.C)).ToList();
            for (int i = 0; i < rot; i++)
            {
                cur = cur.Select(c => new Cell(c.C, -c.R)).ToList();
            }
            return Normalize(cur);
        }

        // 4 向旋转 + 镜像，去掉重复朝向
        public static List<List<Cell>> Orientations(IList<Cell> cells)
        {
            var seen = new HashSet<string>();
            var res = new List<List<Cell>>();
            for (int m = 0; m < 2; m++)
            {
                for (int r = 0; r < 4; r++)
                {
                    var t = Transform(cells, r, m == 1);
                    string key = string.Join(";", t.Select(c => c.ToString()));
                    if (seen.Add(key)) res.Add(t);
                }
            }
            return res;
        }
    }

    public sealed class Piece
    {
        public int Id;
        public string Name;
        public string Type;
        public int Size;
        public List<Cell> Cells; // 归一化后的基础朝向
    }

    public sealed class Board
    {
        public const int Base = -2;    // 武器底板（可装位，未被占用）
        public const int Outside = -1; // 武器轮廓之外

        public readonly HashSet<Cell> Weapon;
        public readonly int Rows;
        public readonly int Cols;
        private readonly Dictionary<Cell, int> occ = new Dictionary<Cell, int>();
        private readonly Dictionary<int, List<Cell>> placed = new Dictionary<int, List<Cell>>();

        public Board(IList<Cell> weaponCells)
        {
            var norm = Shape.Normalize(weaponCells);
            Weapon = new HashSet<Cell>(norm);
            Rows = norm.Max(c => c.R) + 1;
            Cols = norm.Max(c => c.C) + 1;
        }

        public int UsedCells { get { return occ.Count; } }
        public int PlacedCount { get { return placed.Count; } }
        public bool IsPlaced(int id) { return placed.ContainsKey(id); }
        public IEnumerable<int> PlacedIds { get { return placed.Keys; } }

        public List<Cell> CellsOf(int id)
        {
            List<Cell> cells;
            return placed.TryGetValue(id, out cells) ? cells : null;
        }

        public int OwnerAt(Cell c)
        {
            if (!Weapon.Contains(c)) return Outside;
            int id;
            return occ.TryGetValue(c, out id) ? id : Base;
        }

        public bool CanPlace(IList<Cell> cells)
        {
            var seen = new HashSet<Cell>();
            foreach (var c in cells)
            {
                if (!Weapon.Contains(c) || occ.ContainsKey(c) || !seen.Add(c)) return false;
            }
            return true;
        }

        public bool Place(int id, IList<Cell> cells)
        {
            if (placed.ContainsKey(id) || !CanPlace(cells)) return false;
            var copy = cells.ToList();
            foreach (var c in copy) occ[c] = id;
            placed[id] = copy;
            return true;
        }

        public void Remove(int id)
        {
            List<Cell> cells;
            if (!placed.TryGetValue(id, out cells)) return;
            foreach (var c in cells) occ.Remove(c);
            placed.Remove(id);
        }

        // 贪心自动拼：大模块优先，每个模块取第一个能放的朝向与位置。用于“自动拼一版”演示。
        public void AutoFill(IList<Piece> pieces)
        {
            var anchors = Weapon.OrderBy(c => c.R).ThenBy(c => c.C).ToList();
            foreach (var p in pieces.OrderByDescending(x => x.Size).ThenBy(x => x.Id))
            {
                if (placed.ContainsKey(p.Id)) continue;
                bool done = false;
                foreach (var o in Shape.Orientations(p.Cells))
                {
                    if (done) break;
                    foreach (var a in anchors)
                    {
                        int dr = a.R - o[0].R;
                        int dc = a.C - o[0].C;
                        var abs = o.Select(c => new Cell(c.R + dr, c.C + dc)).ToList();
                        if (CanPlace(abs))
                        {
                            Place(p.Id, abs);
                            done = true;
                            break;
                        }
                    }
                }
            }
        }
    }

    // 像素级“离异属边界距离”：每个像素到最近的异属像素的步数（4 邻域）。
    // 外部像素距离为 0；封顶 cap。模块内部会合并，模块之间的交界会形成两侧斜面，即拼缝。
    public static class EdgeField
    {
        public static int[] Distance(int w, int h, int[] owner, int cap)
        {
            int n = w * h;
            var dist = new int[n];
            var q = new Queue<int>();
            for (int i = 0; i < n; i++) dist[i] = -1;
            int[] dx = { 1, -1, 0, 0 };
            int[] dy = { 0, 0, 1, -1 };
            for (int y = 0; y < h; y++)
            {
                for (int x = 0; x < w; x++)
                {
                    int i = y * w + x;
                    if (owner[i] == Board.Outside)
                    {
                        dist[i] = 0;
                        continue;
                    }
                    for (int k = 0; k < 4; k++)
                    {
                        int nx = x + dx[k], ny = y + dy[k];
                        if (nx < 0 || ny < 0 || nx >= w || ny >= h) continue;
                        if (owner[ny * w + nx] != owner[i])
                        {
                            dist[i] = 1;
                            q.Enqueue(i);
                            break;
                        }
                    }
                }
            }
            while (q.Count > 0)
            {
                int i = q.Dequeue();
                int x = i % w, y = i / w;
                if (dist[i] >= cap) continue;
                for (int k = 0; k < 4; k++)
                {
                    int nx = x + dx[k], ny = y + dy[k];
                    if (nx < 0 || ny < 0 || nx >= w || ny >= h) continue;
                    int j = ny * w + nx;
                    if (dist[j] != -1 || owner[j] != owner[i]) continue;
                    dist[j] = dist[i] + 1;
                    q.Enqueue(j);
                }
            }
            for (int i = 0; i < n; i++)
            {
                if (dist[i] == -1) dist[i] = cap;
            }
            return dist;
        }
    }

    public enum JointKind
    {
        ModuleToModule, // 模块与模块：卡扣
        ModuleToBase    // 模块与底板：卡槽
    }

    public struct Joint
    {
        public Cell A;       // 左或上
        public Cell B;       // 右或下
        public bool Vertical; // 共享边为竖边（A 在左、B 在右）
        public JointKind Kind;
    }

    public static class Joints
    {
        // 只在“相邻且归属不同”的格子边上生成接口件。两格都是空底板时不生成。
        public static List<Joint> Build(Board b)
        {
            var list = new List<Joint>();
            foreach (var a in b.Weapon)
            {
                TryAdd(b, list, a, new Cell(a.R, a.C + 1), true);
                TryAdd(b, list, a, new Cell(a.R + 1, a.C), false);
            }
            return list.OrderBy(j => j.A.R).ThenBy(j => j.A.C).ThenBy(j => j.Vertical).ToList();
        }

        private static void TryAdd(Board b, List<Joint> list, Cell a, Cell n, bool vertical)
        {
            if (!b.Weapon.Contains(n)) return;
            int oa = b.OwnerAt(a), on = b.OwnerAt(n);
            if (oa == on) return;
            var kind = (oa >= 0 && on >= 0) ? JointKind.ModuleToModule : JointKind.ModuleToBase;
            list.Add(new Joint { A = a, B = n, Vertical = vertical, Kind = kind });
        }
    }
}
