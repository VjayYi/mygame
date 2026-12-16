using System.IO;
using ProbabilityEdge.Runtime;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace ProbabilityEdge.Editor
{
    // 武器 × 模块拼装实验：场景生成与批处理截图（不依赖 GUI，用于核对纹理渲染）。
    public static class AssemblyLabSetup
    {
        public const string ScenePath = "Assets/ProbabilityEdge/Scenes/AssemblyLab.unity";
        private const string OutDir = "/Users/vjayyi/WeChatProjects/mygame/outputs/prototype";

        [MenuItem("Probability Edge/Prepare Assembly Lab")]
        public static void Prepare()
        {
            if (File.Exists(ScenePath)) return;
            Directory.CreateDirectory("Assets/ProbabilityEdge/Scenes");
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            var go = new GameObject("AssemblyLab Runner");
            go.AddComponent<AssemblyLabRunner>();
            EditorSceneManager.SaveScene(scene, ScenePath);
            AssetDatabase.Refresh();
        }

        // 批处理：导出两张纹理截图（空武器 / 自动拼一版），用于核对程序生成的斜面、卡扣与裁剪图案
        public static void Snapshot()
        {
            Directory.CreateDirectory(OutDir);
            var go = new GameObject("snapshot");
            var runner = go.AddComponent<AssemblyLabRunner>();
            runner.Init();

            var empty = runner.RenderNow();
            File.WriteAllBytes(Path.Combine(OutDir, "unity_board_empty.png"), empty.EncodeToPNG());

            runner.AutoFill();
            var filled = runner.RenderNow();
            File.WriteAllBytes(Path.Combine(OutDir, "unity_board_autofill.png"), filled.EncodeToPNG());

            Object.DestroyImmediate(go);
            Debug.Log("ASSEMBLY_LAB_SNAPSHOT_OK: " + OutDir);
        }
    }
}
