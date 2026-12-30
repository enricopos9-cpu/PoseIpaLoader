using System;
using System.Drawing;
using System.IO;
using System.Runtime.InteropServices;
using System.Windows.Forms;
using Microsoft.Web.WebView2.WinForms;
using Microsoft.Web.WebView2.Core;

class Window : Form {
    readonly WebView2 view = new WebView2();
    protected override void WndProc(ref Message m) {
        base.WndProc(ref m);
        if(m.Msg == 0x219 && view != null && !view.IsDisposed && view.CoreWebView2 != null)
            view.CoreWebView2.PostWebMessageAsString("devices");
    }
    [DllImport("shell32.dll")] static extern int SetCurrentProcessExplicitAppUserModelID(string id);
    [DllImport("user32.dll")] static extern bool SetProcessDPIAware();
    [DllImport("dwmapi.dll")] static extern int DwmSetWindowAttribute(IntPtr hwnd, int attribute, ref int value, int size);
    protected override void OnHandleCreated(EventArgs e) {
        base.OnHandleCreated(e);
        if (SystemInformation.HighContrast) return;
        // Windows 11 caption and text colors. Unsupported attributes leave native defaults.
        int caption = ColorTranslator.ToWin32(Color.FromArgb(21, 33, 75));
        int text = ColorTranslator.ToWin32(Color.White);
        DwmSetWindowAttribute(Handle, 35, ref caption, sizeof(int));
        DwmSetWindowAttribute(Handle, 36, ref text, sizeof(int));
    }
    [STAThread] static void Main(string[] args) {
        if(args.Length == 1 && args[0]=="--pick") {
            SetProcessDPIAware();
            using(var file = new OpenFileDialog { Filter = "IPA (*.ipa)|*.ipa", CheckFileExists = true })
            using(var owner = new Form { TopMost = true, ShowInTaskbar = false, Opacity = 0 }) {
                owner.Show();
                if(file.ShowDialog(owner)==DialogResult.OK) {
                    var bytes = System.Text.Encoding.UTF8.GetBytes(file.FileName);
                    Console.OpenStandardOutput().Write(bytes, 0, bytes.Length);
                }
            }
            return;
        }
        if(args.Length == 0) {
            var root = Directory.GetParent(Application.StartupPath).FullName;
            var start = new System.Diagnostics.ProcessStartInfo(
                Path.Combine(root, ".venv", "Scripts", "pythonw.exe"), "desktop.py");
            start.WorkingDirectory = root;
            start.UseShellExecute = false;
            start.CreateNoWindow = true;
            System.Diagnostics.Process.Start(start);
            return;
        }
        if(args.Length==2 && args[0]=="--notify") {
            using(var notification=new NotifyIcon()) {
                notification.Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
                notification.Visible=true;
                notification.ShowBalloonTip(7000,"Pose's Ipa Loader",args[1],ToolTipIcon.Info);
                var timer=new Timer { Interval=9000 };
                timer.Tick += delegate { Application.ExitThread(); };
                timer.Start();
                Application.Run();
            }
            return;
        }
        int port;
        if(args.Length != 1 || !int.TryParse(args[0], out port)) return;
        SetProcessDPIAware();
        SetCurrentProcessExplicitAppUserModelID("Pose.IpaLoader.Desktop");
        Application.EnableVisualStyles();
        Application.Run(new Window("http://127.0.0.1:" + port + "/"));
    }

    Window(string url) {
        Text = "Pose's Ipa Loader";
        Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        StartPosition = FormStartPosition.CenterScreen;
        Size = new Size(1110,880);
        MinimumSize = new Size(440,540);
        BackColor = Color.FromArgb(9,14,32);
        view.Dock = DockStyle.Fill;
        view.DefaultBackgroundColor = BackColor;
        Controls.Add(view);
        var tray=new NotifyIcon {Icon=Icon,Text=Text};
        var menu=new ContextMenuStrip();
        EventHandler restore=delegate {
            Show(); WindowState=FormWindowState.Normal; Activate(); tray.Visible=false;
        };
        menu.Items.Add("Pose's Ipa Loader",null,restore);
        menu.Items.Add("×  Pose's Ipa Loader",null,delegate { Close(); });
        tray.ContextMenuStrip=menu;
        tray.DoubleClick+=restore;
        Resize+=delegate {
            if(WindowState==FormWindowState.Minimized) { tray.Visible=true; Hide(); }
        };
        FormClosed+=delegate {tray.Dispose();menu.Dispose();};
        Shown += async delegate {
            try {
                string folder = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"PoseIpaLoader","WebView");
                var env = await CoreWebView2Environment.CreateAsync(null, folder);
                await view.EnsureCoreWebView2Async(env);
                var core = view.CoreWebView2;
                core.Settings.IsPasswordAutosaveEnabled = false;
                core.Settings.IsGeneralAutofillEnabled = false;
                core.NewWindowRequested += (s,e) => e.Handled = true;
                core.NavigationStarting += (s,e) => e.Cancel = e.Uri != url;
                core.Navigate(url);
            } catch (Exception ex) {
                MessageBox.Show(ex.Message, Text);
                Close();
            }
        };
    }
}
