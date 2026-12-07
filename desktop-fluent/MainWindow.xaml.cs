using System;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using InvisMark.Desktop.Pages;
using InvisMark.Desktop.Services;

namespace InvisMark.Desktop;

public partial class MainWindow : Window
{
    public static BackendHost Host { get; } = new();

    private HomePage? _home;
    private EmbedPage? _embed;
    private DetectPage? _detect;
    private BatchPage? _batch;
    private SettingsPage? _settings;

    private bool _ready;

    public MainWindow()
    {
        InitializeComponent();
        // 玻璃底板与 DWM 圆角都依赖窗口句柄，必须等 SourceInitialized 之后再套
        SourceInitialized += (_, _) => ThemeWatcher.Apply(this);
        StateChanged += (_, _) => SyncMaximizeIcon();
        FitToWorkArea();
        _ready = true;
        NavHome.IsChecked = true;
        ShowPage(NavHome);
    }

    /// <summary>最大化/还原时切换标题栏图标（几何图形自绘，不依赖图标字体）。</summary>
    private void SyncMaximizeIcon()
    {
        if (MaxButton is null)
        {
            return;
        }
        bool maximized = WindowState == WindowState.Maximized;
        MaxButton.Content = maximized ? BuildRestoreGlyph() : BuildMaximizeGlyph();
        MaxButton.ToolTip = maximized ? "还原" : "最大化";
    }

    private static System.Windows.Media.Brush GlyphBrush() =>
        (System.Windows.Media.Brush)Application.Current.Resources["TextPrimaryBrush"];

    private static System.Windows.Controls.Canvas GlyphCanvas()
    {
        var canvas = new System.Windows.Controls.Canvas { Width = 10, Height = 10 };
        return canvas;
    }

    /// <summary>最大化图标：一个 10×10 空心方框。</summary>
    private static System.Windows.Controls.Canvas BuildMaximizeGlyph()
    {
        var canvas = GlyphCanvas();
        canvas.Children.Add(new System.Windows.Shapes.Rectangle
        {
            Width = 10,
            Height = 10,
            RadiusX = 1.5,
            RadiusY = 1.5,
            StrokeThickness = 1,
            Stroke = GlyphBrush(),
        });
        return canvas;
    }

    /// <summary>还原图标：前面小方框 + 后面露出的方框边。</summary>
    private static System.Windows.Controls.Canvas BuildRestoreGlyph()
    {
        var canvas = GlyphCanvas();
        var back = new System.Windows.Shapes.Rectangle
        {
            Width = 8,
            Height = 8,
            RadiusX = 1.2,
            RadiusY = 1.2,
            StrokeThickness = 1,
            Stroke = GlyphBrush(),
        };
        System.Windows.Controls.Canvas.SetLeft(back, 2);
        System.Windows.Controls.Canvas.SetTop(back, 0);
        var front = new System.Windows.Shapes.Rectangle
        {
            Width = 8,
            Height = 8,
            RadiusX = 1.2,
            RadiusY = 1.2,
            StrokeThickness = 1,
            Stroke = GlyphBrush(),
            Fill = System.Windows.Media.Brushes.Transparent,
        };
        System.Windows.Controls.Canvas.SetLeft(front, 0);
        System.Windows.Controls.Canvas.SetTop(front, 2);
        canvas.Children.Add(back);
        canvas.Children.Add(front);
        return canvas;
    }

    /// <summary>
    /// 默认 1180×780 在 125% 缩放的小屏上会超出工作区（窗口被裁、内容被切）。
    /// 这里按工作区收一次，并始终居中。
    /// </summary>
    private void FitToWorkArea()
    {
        Rect area = SystemParameters.WorkArea;
        Width = Math.Min(1180, area.Width * 0.94);
        Height = Math.Min(780, area.Height * 0.92);
        Left = area.Left + (area.Width - Width) / 2;
        Top = area.Top + (area.Height - Height) / 2;
    }

    private void Nav_Checked(object sender, RoutedEventArgs e)
    {
        if (!_ready || PageHost is null)
        {
            return;
        }
        if (sender is RadioButton button)
        {
            ShowPage(button);
        }
    }

    private void ShowPage(RadioButton button)
    {
        UserControl? page = button.Name switch
        {
            "NavEmbed" => _embed ??= new EmbedPage(),
            "NavDetect" => _detect ??= new DetectPage(),
            "NavBatch" => _batch ??= new BatchPage(),
            "NavSettings" => _settings ??= new SettingsPage(),
            _ => _home ??= new HomePage(),
        };
        PageHost.Content = page;
    }

    private void TitleBar_MouseLeftButtonDown(object sender, MouseButtonEventArgs e)
    {
        if (e.ClickCount == 2)
        {
            ToggleMaximize();
            return;
        }
        DragMove();
    }

    private void Minimize_Click(object sender, RoutedEventArgs e) => WindowState = WindowState.Minimized;

    private void Maximize_Click(object sender, RoutedEventArgs e) => ToggleMaximize();

    private void ToggleMaximize() =>
        WindowState = WindowState == WindowState.Maximized ? WindowState.Normal : WindowState.Maximized;

    private void Close_Click(object sender, RoutedEventArgs e) => Close();
}

/// <summary>全局共享的后端实例（调用随包的 InvisMarkCLI.exe）</summary>
public sealed class BackendHost
{
    public Backend Backend { get; } = new();
}


