using System;
using System.Collections.Generic;
using System.Linq;
using ProbabilityEdge.Core.Assembly;
using UnityEngine;

namespace ProbabilityEdge.Runtime
{
    // 武器 × 模块拼装实验。纹理由程序生成：武器底板 + 模块统一光照斜面 + 相邻处自动接口件。
    // 操作：点右侧模块选中 -> 点武器格子放置；R 旋转，M 镜像；点已装模块取回重摆；右键取消/移回托盘。
    public sealed class AssemblyLabRunner : MonoBehaviour
    {
        public const int CellPx = 64;   // 单格像素
        private const int Bevel = 14;   // 斜面宽度（像素）
        private const int ArtMargin = 9; // 物品图案安全边距：图案只画在边距以内，超出即被“裁剪”

        private static readonly Color Steel = new Color(0.36f, 0.38f, 0.44f);
        private static readonly Vector3 Light = new Vector3(-0.46f, -0.63f, 0.75f); // 左上方光源（屏幕坐标 y 向下）

        private Board board;
        private List<Piece> pieces;
        private readonly Dictionary<int, int> rotOf = new Dictionary<int, int>();
        private readonly Dictionary<int, bool> mirrorOf = new Dictionary<int, bool>();
        private int holdId = -1;
        private bool showJoints = true;
        private bool showGrid = true;
        private bool dirty = true;
        private Texture2D tex;
        private Rect boardRect;
        private string weaponName = "";
        private int weaponVolume;
        private GUIStyle labelStyle;
        private GUIStyle helpStyle;
        private GUIStyle rowStyle;

        public bool Ready { get { return board != null; } }

        private void Start()
        {
            Init();
        }

        public void Init()
        {
            var ta = Resources.Load<TextAsset>("AssemblyLab/lab");
            if (ta == null) throw new Exception("找不到 Resources/AssemblyLab/lab.json，请先运行 export_lab.py");
            var data = JsonUtility.FromJson<LabData>(ta.text);
            board = new Board(Shape.Parse(data.weapon.cells));
            weaponName = data.weapon.name + "（" + data.weapon.form + "）";
            weaponVolume = data.weapon.volume;
            pieces = data.modules.Select(m => new Piece
            {
                Id = m.id,
                Name = m.name,
                Type = m.type,
                Size = m.size,
                Cells = Shape.Parse(m.cells),
            }).ToList();
            foreach (var p in pieces)
            {
                rotOf[p.Id] = 0;
                mirrorOf[p.Id] = false;
            }
            dirty = true;
        }

        public void AutoFill()
        {
            if (!Ready) return;
            board.AutoFill(pieces);
            dirty = true;
        }

        public void Clear()
        {
            if (!Ready) return;
            foreach (var p in pieces) board.Remove(p.Id);
            holdId = -1;
            dirty = true;
        }

        // 离线渲染（用于批处理截图核对纹理，不依赖 OnGUI）
        public Texture2D RenderNow()
        {
            if (!Ready) return null;
            Render();
            return tex;
        }

        // 每个模块当前朝向的格子（相对于其自身归一化后的位置）
        private List<Cell> OrientedCells(int id)
        {
            var p = pieces.First(x => x.Id == id);
            return Shape.Transform(p.Cells, rotOf[id], mirrorOf[id]);
        }

        private Cell? HoverCell(Vector2 mouse)
        {
            if (!boardRect.Contains(mouse)) return null;
            int c = (int)((mouse.x - boardRect.x) / CellPx);
            int r = (int)((mouse.y - boardRect.y) / CellPx);
            return new Cell(r, c);
        }

        // 把朝向的第一格对齐到悬停格，得到绝对坐标
        private List<Cell> AbsAt(List<Cell> oriented, Cell hover)
        {
            int dr = hover.R - oriented[0].R;
            int dc = hover.C - oriented[0].C;
            return oriented.Select(c => new Cell(c.R + dr, c.C + dc)).ToList();
        }

        private void OnGUI()
        {
            if (!Ready)
            {
                GUI.Label(new Rect(20, 20, 600, 30), "拼装实验未初始化");
                return;
            }
            EnsureStyles();
            HandleKeys();
            Vector2 mouse = Event.current.mousePosition;

            GUI.Label(new Rect(30, 14, 900, 24), weaponName + " · 容积 " + weaponVolume + " 格 · 已装 " + board.PlacedCount + "/" + pieces.Count + " · 占用 " + board.UsedCells + "/" + weaponVolume + " 格", labelStyle);
            boardRect = new Rect(30, 80, board.Cols * CellPx, board.Rows * CellPx);

            if (dirty) Render();
            GUI.DrawTexture(boardRect, tex);

            // 悬停预览：手持模块时显示绿（可放）或红（不可放）的候选格
            var hover = HoverCell(mouse);
            if (holdId >= 0 && hover.HasValue)
            {
                var abs = AbsAt(OrientedCells(holdId), hover.Value);
                bool ok = board.CanPlace(abs);
                GUI.color = ok ? new Color(0.2f, 1f, 0.3f, 0.45f) : new Color(1f, 0.2f, 0.2f, 0.45f);
                foreach (var c in abs)
                {
                    GUI.DrawTexture(CellRect(c), Texture2D.whiteTexture);
                }
                GUI.color = Color.white;
            }

            // 已装模块的名称标签（放在格子质心）
            foreach (var id in board.PlacedIds.ToList())
            {
                var cells = board.CellsOf(id);
                var p = pieces.First(x => x.Id == id);
                float cr = (float)cells.Average(c => c.R) + 0.5f;
                float cc = (float)cells.Average(c => c.C) + 0.5f;
                var center = new Vector2(boardRect.x + cc * CellPx, boardRect.y + cr * CellPx);
                GUI.Label(new Rect(center.x - 70, center.y - 16, 140, 34), p.Name + "\n" + p.Type + "·" + p.Size + "格", labelStyle);
            }

            DrawTray(mouse);
            DrawControls();
            DrawHelp();

            HandleMouse(mouse);
        }

        private Rect CellRect(Cell c)
        {
            return new Rect(boardRect.x + c.C * CellPx, boardRect.y + c.R * CellPx, CellPx, CellPx);
        }

        private void EnsureStyles()
        {
            if (labelStyle != null) return;
            labelStyle = new GUIStyle(GUI.skin.label) { fontSize = 12, fontStyle = FontStyle.Bold, alignment = TextAnchor.MiddleCenter, wordWrap = false };
            labelStyle.normal.textColor = Color.white;
            helpStyle = new GUIStyle(GUI.skin.label) { fontSize = 13, wordWrap = true };
            rowStyle = new GUIStyle(GUI.skin.button) { alignment = TextAnchor.MiddleLeft, fontSize = 13 };
        }

        private void HandleKeys()
        {
            var e = Event.current;
            if (e.type != EventType.KeyDown || holdId < 0) return;
            if (e.keyCode == KeyCode.R)
            {
                rotOf[holdId] = (rotOf[holdId] + 1) % 4;
                e.Use();
            }
            else if (e.keyCode == KeyCode.M)
            {
                mirrorOf[holdId] = !mirrorOf[holdId];
                e.Use();
            }
        }

        private void HandleMouse(Vector2 mouse)
        {
            var e = Event.current;
            if (e.type != EventType.MouseDown) return;
            var hover = HoverCell(mouse);
            if (hover.HasValue && boardRect.Contains(mouse))
            {
                var c = hover.Value;
                bool inWeapon = board.OwnerAt(c) != Board.Outside;
                int owner = board.OwnerAt(c);
                if (e.button == 0)
                {
                    if (owner >= 0 && holdId < 0)
                    {
                        // 点已装模块：取回并手持，朝向保留
                        holdId = owner;
                        board.Remove(owner);
                        dirty = true;
                    }
                    else if (holdId >= 0 && inWeapon)
                    {
                        if (board.Place(holdId, AbsAt(OrientedCells(holdId), c)))
                        {
                            holdId = -1;
                            dirty = true;
                        }
                    }
                    e.Use();
                    return;
                }
                if (e.button == 1)
                {
                    if (holdId >= 0) holdId = -1;
                    else if (owner >= 0)
                    {
                        board.Remove(owner);
                        dirty = true;
                    }
                    e.Use();
                    return;
                }
            }
        }

        private void DrawTray(Vector2 mouse)
        {
            float x = 800, y = 80;
            GUI.Label(new Rect(x, y - 2, 460, 24), "模块托盘（点选后，再点武器格子放置）", labelStyle);
            y += 28;
            foreach (var p in pieces)
            {
                bool placedNow = board.IsPlaced(p.Id);
                var row = new Rect(x, y, 470, 30);
                GUI.enabled = !placedNow;
                string tag = placedNow ? "  [已装]" : (holdId == p.Id ? "  [手持]" : "");
                string text = p.Name + "  " + p.Type + " · " + p.Size + "格 · " + p.Cells.Count + "格形 " + tag;
                var saved = GUI.color;
                GUI.color = new Color(1, 1, 1, 1);
                if (GUI.Button(row, text, rowStyle) && !placedNow)
                {
                    holdId = p.Id;
                }
                GUI.enabled = true;
                // 色块提示类型颜色
                GUI.color = TypeColor(p.Type);
                GUI.DrawTexture(new Rect(x - 16, y + 8, 10, 14), Texture2D.whiteTexture);
                GUI.color = saved;
                y += 33;
            }
            if (holdId >= 0)
            {
                var p = pieces.First(q => q.Id == holdId);
                GUI.Label(new Rect(x, y + 6, 470, 24), "手持：" + p.Name + "   R 旋转 · M 镜像 · 右键取消", labelStyle);
            }
        }

        private void DrawControls()
        {
            float x = 30, y = 80 + board.Rows * CellPx + 24;
            if (GUI.Button(new Rect(x, y, 120, 30), "清空武器")) Clear();
            if (GUI.Button(new Rect(x + 130, y, 150, 30), "自动拼一版（贪心）")) AutoFill();
            bool j = GUI.Toggle(new Rect(x + 300, y, 150, 30), showJoints, "显示接口件");
            if (j != showJoints) { showJoints = j; dirty = true; }
            bool g = GUI.Toggle(new Rect(x + 450, y, 150, 30), showGrid, "显示底板格线");
            if (g != showGrid) { showGrid = g; dirty = true; }
        }

        private void DrawHelp()
        {
            float y = 80 + board.Rows * CellPx + 70;
            string help =
                "操作：左键点托盘模块选中，再左键点武器格子放下；放在红色格子上会失败。\n" +
                "左键点已装模块可取回重摆（朝向保留）。R 旋转手持模块，M 镜像，右键取消手持或把已装模块移回托盘。\n" +
                "拼缝：模块与模块之间是亮色卡扣，模块与底板之间是深色卡槽；两侧斜面由程序根据格子相邻关系生成。\n" +
                "物品图案只画在模块内侧安全边距以内（条纹+中心圆），超出边距的部分不画，演示“按格子裁剪”。";
            GUI.Label(new Rect(30, y, 1240, 120), help, helpStyle);
        }

        private static Color TypeColor(string type)
        {
            switch (type)
            {
                case "伤害": return new Color32(201, 70, 61, 255);
                case "防御": return new Color32(47, 111, 176, 255);
                case "能源": return new Color32(201, 154, 30, 255);
                case "过牌": return new Color32(46, 138, 88, 255);
                case "控制": return new Color32(122, 79, 181, 255);
                case "状态": return new Color32(23, 133, 127, 255);
                case "节奏": return new Color32(197, 101, 42, 255);
                case "加速": return new Color32(160, 82, 45, 255);
                case "回复": return new Color32(200, 80, 127, 255);
                case "辅助": return new Color32(95, 127, 150, 255);
                default: return new Color32(91, 95, 102, 255);
            }
        }

        private void Render()
        {
            int W = board.Cols * CellPx;
            int H = board.Rows * CellPx;
            if (tex == null || tex.width != W || tex.height != H)
            {
                tex = new Texture2D(W, H, TextureFormat.RGBA32, false)
                {
                    wrapMode = TextureWrapMode.Clamp,
                    filterMode = FilterMode.Bilinear,
                };
            }
            int n = W * H;

            // 1) 归属图（图像坐标：y 从上到下）
            var owner = new int[n];
            for (int y = 0; y < H; y++)
            {
                for (int x = 0; x < W; x++)
                {
                    owner[y * W + x] = board.OwnerAt(new Cell(y / CellPx, x / CellPx));
                }
            }

            // 2) 边缘距离场
            var dist = EdgeField.Distance(W, H, owner, Bevel);
            var height = new float[n];
            for (int i = 0; i < n; i++)
            {
                height[i] = owner[i] == Board.Outside ? 0f : Mathf.Min(dist[i], Bevel);
            }

            // 3) 每个模块的中心（用于图案）
            var centers = new Dictionary<int, Vector2>();
            foreach (var id in board.PlacedIds)
            {
                var cells = board.CellsOf(id);
                centers[id] = new Vector2((float)cells.Average(c => c.C) * CellPx + CellPx / 2f,
                                          (float)cells.Average(c => c.R) * CellPx + CellPx / 2f);
            }

            // 4) 统一光照着色
            var typeColorOf = new Dictionary<int, Color>();
            foreach (var p in pieces) typeColorOf[p.Id] = TypeColor(p.Type);
            var img = new Color32[n];
            for (int y = 0; y < H; y++)
            {
                for (int x = 0; x < W; x++)
                {
                    int i = y * W + x;
                    int o = owner[i];
                    if (o == Board.Outside)
                    {
                        img[i] = new Color32(0, 0, 0, 0);
                        continue;
                    }
                    float gx = Sample(height, W, H, x + 1, y) - Sample(height, W, H, x - 1, y);
                    float gy = Sample(height, W, H, x, y + 1) - Sample(height, W, H, x, y - 1);
                    Vector3 nrm = new Vector3(-gx * 0.5f, -gy * 0.5f, 1f).normalized;
                    float diffuse = Mathf.Max(0f, Vector3.Dot(nrm, Light));
                    float intensity = 0.42f + 0.72f * diffuse;

                    Color baseCol;
                    if (o == Board.Base)
                    {
                        baseCol = Steel;
                    }
                    else
                    {
                        baseCol = typeColorOf[o];
                    }
                    Color col = baseCol * intensity;
                    col.a = 1f;

                    // 底板的格线（只在底板上画，模块内部无格线 -> 模块看起来是整块）
                    if (o == Board.Base && showGrid && (x % CellPx == 0 || y % CellPx == 0))
                    {
                        col *= 0.8f;
                    }

                    // 物品图案：只在安全边距以内画（条纹 + 中心圆），超出即裁掉
                    if (o >= 0 && dist[i] >= ArtMargin)
                    {
                        if (((x + y) / 10) % 2 == 0) col *= 1.1f;
                        Vector2 c = centers[o];
                        float d = Vector2.Distance(new Vector2(x, y), c);
                        if (d < 16f) col = Color.Lerp(col, Color.white, 0.35f);
                        else if (Mathf.Abs(d - 22f) < 1.6f) col = Color.Lerp(col, Color.white, 0.6f);
                    }

                    // 外缘/拼缝轮廓线：距离为 1 的像素压暗，形成清晰的边
                    if (dist[i] == 1) col *= 0.45f;

                    img[i] = col;
                }
            }

            // 5) 接口件：画在共享边中点
            if (showJoints)
            {
                foreach (var j in Joints.Build(board))
                {
                    float cx, cy, hw, hh;
                    if (j.Vertical)
                    {
                        cx = (j.A.C + 1) * CellPx;
                        cy = (j.A.R + 0.5f) * CellPx;
                        hw = 5f;
                        hh = 15f;
                    }
                    else
                    {
                        cx = (j.A.C + 0.5f) * CellPx;
                        cy = (j.A.R + 1) * CellPx;
                        hw = 15f;
                        hh = 5f;
                    }
                    DrawJoint(img, W, H, cx, cy, hw, hh, j.Kind);
                }
            }

            // 6) 翻转写入纹理（Texture2D 第 0 行在底部）
            var flipped = new Color32[n];
            for (int y = 0; y < H; y++)
            {
                Array.Copy(img, y * W, flipped, (H - 1 - y) * W, W);
            }
            tex.SetPixels32(flipped);
            tex.Apply();
            dirty = false;
        }

        private static float Sample(float[] h, int W, int H, int x, int y)
        {
            if (x < 0 || y < 0 || x >= W || y >= H) return 0f;
            return h[y * W + x];
        }

        private static void DrawJoint(Color32[] img, int W, int H, float cx, float cy, float hw, float hh, JointKind kind)
        {
            int x0 = Mathf.Max(0, Mathf.FloorToInt(cx - hw - 1));
            int x1 = Mathf.Min(W - 1, Mathf.CeilToInt(cx + hw + 1));
            int y0 = Mathf.Max(0, Mathf.FloorToInt(cy - hh - 1));
            int y1 = Mathf.Min(H - 1, Mathf.CeilToInt(cy + hh + 1));
            for (int y = y0; y <= y1; y++)
            {
                for (int x = x0; x <= x1; x++)
                {
                    float dx = Mathf.Abs(x + 0.5f - cx);
                    float dy = Mathf.Abs(y + 0.5f - cy);
                    if (dx > hw || dy > hh) continue;
                    Color col;
                    if (kind == JointKind.ModuleToModule)
                    {
                        // 亮色金属卡扣，中心一个孔
                        col = new Color(0.88f, 0.9f, 0.94f);
                        if (dx > hw - 1.5f || dy > hh - 1.5f) col = new Color(0.12f, 0.13f, 0.16f);
                        if (dx < 1.6f && dy < 1.6f) col = new Color(0.25f, 0.27f, 0.3f);
                    }
                    else
                    {
                        // 深色卡槽，中心一根亮色插销
                        col = new Color(0.1f, 0.11f, 0.13f);
                        if (dx > hw - 1.5f || dy > hh - 1.5f) col = new Color(0.04f, 0.04f, 0.05f);
                        if (dx < 3f && dy < 3f) col = new Color(0.8f, 0.82f, 0.86f);
                    }
                    img[y * W + x] = new Color32((byte)(col.r * 255), (byte)(col.g * 255), (byte)(col.b * 255), 255);
                }
            }
        }

        [Serializable]
        private sealed class LabData
        {
            public WeaponData weapon;
            public ModuleData[] modules;
        }

        [Serializable]
        private sealed class WeaponData
        {
            public string name;
            public int volume;
            public string form;
            public string cells;
        }

        [Serializable]
        private sealed class ModuleData
        {
            public int id;
            public string name;
            public string type;
            public int size;
            public string shape;
            public string cells;
        }
    }
}
