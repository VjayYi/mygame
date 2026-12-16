using System;
using System.Collections.Generic;
using System.Linq;
using ProbabilityEdge.Core.Assembly;

// 拼装实验纯逻辑测试：朝向、放置规则、边缘距离场、接口件、自动拼。
internal static class AssemblyLayoutTests
{
    private static Action<bool, string> check;

    internal static void Run(Action<string, Action> run, Action<bool, string> assertion)
    {
        check = assertion;
        run("拼装：朝向数量与旋转镜像还原", Orientations);
        run("拼装：放置规则（越界、重叠、重复、取回）", Placement);
        run("拼装：像素边缘距离场", EdgeDistance);
        run("拼装：接口件只在异属相邻边生成", JointRules);
        run("拼装：自动拼一版填满矩形", AutoFillRectangle);
    }

    private static List<Cell> Cells(params int[] rc)
    {
        var list = new List<Cell>();
        for (int i = 0; i < rc.Length; i += 2) list.Add(new Cell(rc[i], rc[i + 1]));
        return Shape.Normalize(list);
    }

    // 绝对坐标：放置测试必须保留位置，不能归一化
    private static List<Cell> Abs(params int[] rc)
    {
        var list = new List<Cell>();
        for (int i = 0; i < rc.Length; i += 2) list.Add(new Cell(rc[i], rc[i + 1]));
        return list;
    }

    private static void Equal<T>(T expected, T actual, string message)
    {
        check(EqualityComparer<T>.Default.Equals(expected, actual), message + "，预期=" + expected + "，实际=" + actual);
    }

    private static void Orientations()
    {
        Equal(2, Shape.Orientations(Cells(0, 0, 0, 1, 0, 2)).Count, "直3 只有 2 个朝向");
        Equal(1, Shape.Orientations(Cells(0, 0, 0, 1, 1, 0, 1, 1)).Count, "方形只有 1 个朝向");
        Equal(8, Shape.Orientations(Cells(0, 0, 1, 0, 2, 0, 2, 1)).Count, "L4 有 8 个朝向");

        var l = Cells(0, 0, 1, 0, 2, 0, 2, 1);
        var back = Shape.Transform(l, 4, false);
        Equal(string.Join(";", l.Select(c => c.ToString())), string.Join(";", back.Select(c => c.ToString())), "旋转 4 次回到原形");
        var mm = Shape.Transform(Shape.Transform(l, 0, true), 0, true);
        Equal(string.Join(";", l.Select(c => c.ToString())), string.Join(";", mm.Select(c => c.ToString())), "镜像两次回到原形");
    }

    private static void Placement()
    {
        var board = new Board(Cells(0, 0, 0, 1, 1, 0, 1, 1)); // 2x2 武器
        Equal(true, board.Place(1, Abs(0, 0, 0, 1)), "横条放进空底板");
        Equal(false, board.Place(2, Abs(0, 1, 1, 1)), "与模块1重叠应被拒绝");
        Equal(false, board.Place(3, Abs(0, 0, 0, 1, 0, 2)), "越界应被拒绝");
        Equal(false, board.Place(1, Abs(1, 0)), "同一模块重复放置应被拒绝");
        Equal(1, board.PlacedCount, "只放入了一个模块");
        Equal(2, board.UsedCells, "占用 2 格");
        Equal(1, board.OwnerAt(new Cell(0, 1)), "归属查询");
        Equal(Board.Base, board.OwnerAt(new Cell(1, 0)), "空底板归属为 Base");
        Equal(Board.Outside, board.OwnerAt(new Cell(5, 5)), "轮廓外归属为 Outside");
        board.Remove(1);
        Equal(0, board.UsedCells, "取回后占用清零");
        Equal(true, board.Place(2, Abs(0, 1, 1, 1)), "取回后可以重新放置");
    }

    private static void EdgeDistance()
    {
        int[] owner = { -1, 5, 5, 5, -1 };
        int[] d = EdgeField.Distance(5, 1, owner, 10);
        Equal(0, d[0], "外部像素距离 0");
        Equal(1, d[1], "边界像素距离 1");
        Equal(2, d[2], "中心像素距离 2");
        Equal(1, d[3], "另一侧边界距离 1");
        Equal(0, d[4], "外部像素距离 0（右侧）");

        // 两个模块相邻：交界两侧都是距离 1，形成拼缝斜面
        int[] two = { -1, 1, 1, 2, 2, -1 };
        int[] d2 = EdgeField.Distance(6, 1, two, 10);
        Equal(1, d2[1], "模块1 靠交界");
        Equal(1, d2[2], "模块1 靠交界（右）");
        Equal(1, d2[3], "模块2 靠交界");
        Equal(1, d2[4], "模块2 靠外边");
    }

    private static void JointRules()
    {
        var board = new Board(Abs(0, 0, 0, 1, 0, 2));
        board.Place(1, Abs(0, 0));
        board.Place(2, Abs(0, 1));
        var joints = Joints.Build(board);
        Equal(2, joints.Count, "三格一行，两条边有异属");
        Equal(JointKind.ModuleToModule, joints[0].Kind, "模块1与模块2之间是卡扣");
        Equal(JointKind.ModuleToBase, joints[1].Kind, "模块2与空底板之间是卡槽");
        Equal(true, joints.All(j => j.Vertical), "同一行的共享边都是竖边");

        var empty = new Board(Abs(0, 0, 0, 1));
        Equal(0, Joints.Build(empty).Count, "两格都是空底板时不生成接口件");
    }

    private static void AutoFillRectangle()
    {
        var weapon = Cells(0, 0, 0, 1, 0, 2, 1, 0, 1, 1, 1, 2, 2, 0, 2, 1, 2, 2);
        var board = new Board(weapon);
        var pieces = new List<Piece>();
        for (int i = 0; i < 3; i++)
        {
            pieces.Add(new Piece { Id = i, Name = "行" + i, Type = "伤害", Size = 3, Cells = Cells(0, 0, 0, 1, 0, 2) });
        }
        board.AutoFill(pieces);
        Equal(3, board.PlacedCount, "3x3 底板放满三个横条");
        Equal(9, board.UsedCells, "占满 9 格");
        Equal(0, Joints.Build(board).Count(j => j.Kind == JointKind.ModuleToBase), "满格后没有卡槽接口");
    }
}
