using System;
using System.Runtime.InteropServices;
using System.Windows;
using System.Windows.Interop;

namespace InvisMark.Desktop.Services;

/// <summary>
/// 窗口级"液态玻璃"底板：优先 Mica（Win11 22H2+），否则 Acrylic（Win10 1803+）。
///
/// 为什么放在窗口层：WPF 没有 BackdropFilter，无法对任意控件做背景模糊；
/// 唯一可行路径是让 DWM 把桌面的模糊结果画进窗口，再由半透明卡片去"透"。
/// 因此窗口与内容层必须保持 Transparent（见 MainWindow.xaml）。
/// </summary>
internal static class GlassBackdrop
{
    private const int WcaAccentPolicy = 19;
    private const int AccentEnableAcrylicBlurBehind = 4;
    private const int DwmwaUseImmersiveDarkMode = 20;
    private const int DwmwaSystemBackdropType = 38;
    private const int DwmsbtMainWindow = 2;   // Mica

    public static bool Applied { get; private set; }

    public static void Apply(Window window, bool dark)
    {
        try
        {
            var hwnd = new WindowInteropHelper(window).Handle;
            if (hwnd == IntPtr.Zero)
            {
                return;
            }

            var mode = dark ? 1 : 0;
            DwmSetWindowAttribute(hwnd, DwmwaUseImmersiveDarkMode, ref mode, sizeof(int));

            if (SupportsMica())
            {
                var type = DwmsbtMainWindow;
                if (DwmSetWindowAttribute(hwnd, DwmwaSystemBackdropType, ref type, sizeof(int)) == 0)
                {
                    Applied = true;
                    return;
                }
            }

            Applied = EnableAcrylic(hwnd, dark);
        }
        catch
        {
            // 老系统/远程桌面下没有 DWM 组合能力：保持纯色背景，功能不受影响
            Applied = false;
        }
    }

    /// <summary>Mica 需要 Windows 11 22H2（build 22621）以上。</summary>
    private static bool SupportsMica() => Environment.OSVersion.Version.Build >= 22621;

    private static bool EnableAcrylic(IntPtr hwnd, bool dark)
    {
        // GradientColor 是 AABBGGRR（注意字节序），这里取中性灰做底，深浅两套
        var tint = dark ? unchecked((int)0x99202020) : unchecked((int)0xB8F2F2F2);
        var policy = new AccentPolicy
        {
            AccentState = AccentEnableAcrylicBlurBehind,
            AccentFlags = 2,
            GradientColor = tint,
            AnimationId = 0,
        };

        var size = Marshal.SizeOf<AccentPolicy>();
        var ptr = Marshal.AllocHGlobal(size);
        try
        {
            Marshal.StructureToPtr(policy, ptr, false);
            var data = new WindowCompositionAttributeData
            {
                Attribute = WcaAccentPolicy,
                Data = ptr,
                SizeOfData = size,
            };
            return SetWindowCompositionAttribute(hwnd, ref data) != 0;
        }
        finally
        {
            Marshal.FreeHGlobal(ptr);
        }
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct AccentPolicy
    {
        public int AccentState;
        public int AccentFlags;
        public int GradientColor;
        public int AnimationId;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct WindowCompositionAttributeData
    {
        public int Attribute;
        public IntPtr Data;
        public int SizeOfData;
    }

    [DllImport("dwmapi.dll")]
    private static extern int DwmSetWindowAttribute(IntPtr hwnd, int attr, ref int value, int size);

    [DllImport("user32.dll")]
    private static extern int SetWindowCompositionAttribute(IntPtr hwnd, ref WindowCompositionAttributeData data);
}
