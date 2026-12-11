using System.IO.Compression;
using System.Security.Cryptography;
using System.Text;
using System.Text.Encodings.Web;
using System.Text.Json;
using System.Text.RegularExpressions;
using Microsoft.Playwright;
using SkiaSharp;

// ───────────────────────── 启动 / 路由 ─────────────────────────

var builder = WebApplication.CreateBuilder(args);
builder.WebHost.UseUrls("http://0.0.0.0:" + (Environment.GetEnvironmentVariable("PORT") ?? "8781"));
var app = builder.Build();

// 可选访问密码（环境变量 APP_PASSWORD）。启用时使用站内登录页和 HttpOnly Cookie。
var password = Environment.GetEnvironmentVariable("APP_PASSWORD");
var authEnabled = !string.IsNullOrEmpty(password);
var sessionToken = Convert.ToBase64String(RandomNumberGenerator.GetBytes(32));
const string authCookieName = "gtb_auth";

app.UseDefaultFiles();
app.UseStaticFiles();

// 登录接口不需要预先认证；密码不写入 Cookie，只签发随机会话令牌。
app.MapPost("/api/login", (LoginReq r, HttpContext ctx) =>
{
    if (!authEnabled) return Results.Ok(new { authenticated = true });
    var supplied = Encoding.UTF8.GetBytes(r.Password ?? "");
    var expected = Encoding.UTF8.GetBytes(password!);
    if (supplied.Length != expected.Length || !CryptographicOperations.FixedTimeEquals(supplied, expected))
        return Results.Json(new { error = "密码不正确，请重试。" }, statusCode: 401);

    ctx.Response.Cookies.Append(authCookieName, sessionToken, new CookieOptions
    {
        HttpOnly = true,
        Secure = ctx.Request.IsHttps,
        SameSite = SameSiteMode.Strict,
        Path = "/",
        IsEssential = true,
        Expires = DateTimeOffset.UtcNow.AddHours(12)
    });
    return Results.Ok(new { authenticated = true });
});

app.MapPost("/api/logout", (HttpContext ctx) =>
{
    ctx.Response.Cookies.Delete(authCookieName, new CookieOptions { Path = "/", SameSite = SameSiteMode.Strict });
    return Results.Ok();
});

// 静态登录页保持可访问；其余 API 在密码启用时必须携带有效会话 Cookie。
app.Use(async (ctx, next) =>
{
    if (authEnabled && ctx.Request.Path.StartsWithSegments("/api") &&
        !ctx.Request.Path.StartsWithSegments("/api/login"))
    {
        var supplied = ctx.Request.Cookies[authCookieName] ?? "";
        var a = Encoding.UTF8.GetBytes(supplied);
        var b = Encoding.UTF8.GetBytes(sessionToken);
        if (a.Length != b.Length || !CryptographicOperations.FixedTimeEquals(a, b))
        {
            ctx.Response.StatusCode = StatusCodes.Status401Unauthorized;
            await ctx.Response.WriteAsJsonAsync(new { error = "登录已失效，请重新登录。" });
            return;
        }
    }
    await next();
});

var mgr = new JobManager();
mgr.Start();
app.MapGet("/health", () => Results.Ok(new { status = "ok", service = "gallerytocbx" }));

app.MapGet("/api/state", () => Results.Json(new
{
    settings = AppSettings.Current,
    dataDir = Path.GetFullPath(Cfg.DataDir),
    jobs = mgr.Snapshot(),
    logs = mgr.Logs(200)
}));

app.MapPost("/api/jobs", (AddReq r) =>
{
    try { return Results.Json(mgr.Add(r.Url)); }
    catch (Exception ex) { return Results.BadRequest(new { error = ex.Message }); }
});
app.MapPost("/api/jobs/{id}/pause", (string id) => { mgr.Pause(id); return Results.Ok(); });
app.MapPost("/api/jobs/{id}/resume", (string id) => { mgr.Resume(id); return Results.Ok(); });
app.MapPost("/api/jobs/{id}/remove", (string id) => Results.Json(new { removed = mgr.Remove(id) }));

app.MapPost("/api/settings", (AppSettings s) =>
{
    try
    {
        s.SaveDir = Cfg.SafePath(s.SaveDir);
        Directory.CreateDirectory(s.SaveDir);
        if (s.MaxDelay < s.MinDelay) throw new InvalidOperationException("最大等待不能小于最小等待。");
        s.Normalize();
        s.Save();
        AppSettings.Current = s;
        return Results.Json(s);
    }
    catch (Exception ex) { return Results.BadRequest(new { error = ex.Message }); }
});

app.MapGet("/api/dirs", (string path) =>
{
    try
    {
        string full = Cfg.SafePath(path);
        string root = Path.GetFullPath(Cfg.DataDir).TrimEnd('/');
        string parent = full == root ? null : Path.GetDirectoryName(full);
        var dirs = Directory.GetDirectories(full)
            .Select(Path.GetFileName)
            .Where(n => !n.StartsWith("."))
            .OrderBy(n => n, StringComparer.OrdinalIgnoreCase)
            .ToList();
        return Results.Json(new { path = full, parent, dirs });
    }
    catch (Exception ex) { return Results.BadRequest(new { error = ex.Message }); }
});

app.MapPost("/api/mkdir", (MkdirReq r) =>
{
    try
    {
        string name = (r.Name ?? "").Trim();
        if (name.Length == 0 || name.IndexOfAny(new[] { '/', '\\' }) >= 0 || name.StartsWith(".") || name.Contains(".."))
            throw new InvalidOperationException("文件夹名不合法。");
        string full = Path.Combine(Cfg.SafePath(r.Path), name);
        Directory.CreateDirectory(Cfg.SafePath(full));
        return Results.Ok();
    }
    catch (Exception ex) { return Results.BadRequest(new { error = ex.Message }); }
});

app.Run();

// ───────────────────────── 基础类型 ─────────────────────────

record AddReq(string Url);
record MkdirReq(string Path, string Name);

static class Cfg
{
    public static string DataDir = Environment.GetEnvironmentVariable("DATA_DIR") ?? "/data";
    public static string ConfigDir = Environment.GetEnvironmentVariable("CONFIG_DIR") ?? "/config";

    /// <summary>只允许落在数据根目录（/data）之内，防止路径穿越。</summary>
    public static string SafePath(string p)
    {
        string root = Path.GetFullPath(DataDir).TrimEnd('/');
        string full = Path.GetFullPath(string.IsNullOrWhiteSpace(p) ? root : p).TrimEnd('/');
        if (full.Length == 0) full = "/";
        if (full != root && !full.StartsWith(root + "/"))
            throw new InvalidOperationException("路径必须在 " + root + " 之内（请在容器设置里把服务器目录映射到它）。");
        return full;
    }
}

static class Json
{
    public static readonly JsonSerializerOptions Opt = new() { WriteIndented = true, PropertyNameCaseInsensitive = true };
}

class AppSettings
{
    public string SaveDir { get; set; } = "";
    public int MinDelay { get; set; } = 2;
    public int MaxDelay { get; set; } = 5;
    public bool DeleteTemp { get; set; } = true;
    public int AutoResumeMinutes { get; set; } = 60;

    public static AppSettings Current = Load();
    static string CfgPath => Path.Combine(Cfg.ConfigDir, "settings.json");

    static AppSettings Load()
    {
        try
        {
            if (File.Exists(CfgPath))
            {
                var s = JsonSerializer.Deserialize<AppSettings>(File.ReadAllText(CfgPath));
                if (s != null) { s.Normalize(); return s; }
            }
        }
        catch { }
        var n = new AppSettings();
        n.Normalize();
        return n;
    }

    public void Normalize()
    {
        try { SaveDir = Cfg.SafePath(SaveDir); } catch { SaveDir = Path.GetFullPath(Cfg.DataDir).TrimEnd('/'); }
        if (MinDelay < 1) MinDelay = 1;
        if (MaxDelay < MinDelay) MaxDelay = MinDelay;
        if (AutoResumeMinutes < 0) AutoResumeMinutes = 0;
        if (AutoResumeMinutes > 1440) AutoResumeMinutes = 1440;
    }

    public void Save()
    {
        Directory.CreateDirectory(Cfg.ConfigDir);
        File.WriteAllText(CfgPath, JsonSerializer.Serialize(this, Json.Opt));
    }
}

class GalleryMeta
{
    public string Url { get; set; } = "";
    public string Gid { get; set; } = "";
    public string Title { get; set; } = "";
    public string Category { get; set; } = "";
    public string Posted { get; set; } = "";
    public string Language { get; set; } = "";
    public int Total { get; set; }
    public List<string> Tags { get; set; } = new();
    public List<string> PageLinks { get; set; } = new();
}

class WorkState
{
    public GalleryMeta Meta { get; set; }
    public Dictionary<int, string> Files { get; set; } = new();
    public Dictionary<int, string> Names { get; set; } = new();
}

class Scrape
{
    public string Title { get; set; } = "";
    public string Category { get; set; } = "";
    public Dictionary<string, string> Rows { get; set; } = new();
    public List<string> Tags { get; set; } = new();
    public List<string> Links { get; set; } = new();
}

class RateLimitException : Exception
{
    public RateLimitException(string msg) : base(msg) { }
}

// ───────────────────────── 任务队列（一次只跑一本） ─────────────────────────

class Job
{
    public string Id { get; set; }
    public string Url { get; set; }
    public string Gid { get; set; }
    public string Title { get; set; } = "";
    public int Done { get; set; }
    public int Total { get; set; }
    public string Status { get; set; } = "queued"; // queued running paused waiting done error
    public string Message { get; set; } = "";
    public string Output { get; set; } = "";
    public CancellationTokenSource Cts { get; set; }
}

class JobManager
{
    readonly List<Job> _jobs = new();
    readonly object _lock = new();
    readonly SemaphoreSlim _signal = new(0);
    readonly Queue<string> _logs = new();

    public void Start()
    {
        ScanUnfinished();
        Task.Run(Loop);
    }

    void ScanUnfinished()
    {
        try
        {
            var root = Path.Combine(AppSettings.Current.SaveDir, ".work");
            if (!Directory.Exists(root)) return;
            foreach (var d in Directory.GetDirectories(root))
            {
                var sp = Path.Combine(d, "state.json");
                if (!File.Exists(sp)) continue;
                try
                {
                    var st = JsonSerializer.Deserialize<WorkState>(File.ReadAllText(sp), Json.Opt);
                    if (st?.Meta == null) continue;
                    _jobs.Add(new Job
                    {
                        Id = NewId(), Url = st.Meta.Url, Gid = st.Meta.Gid, Title = st.Meta.Title,
                        Done = st.Files.Count, Total = st.Meta.Total, Status = "paused", Message = "上次未完成，可继续"
                    });
                }
                catch { }
            }
        }
        catch { }
    }

    static string NewId() => Guid.NewGuid().ToString("N").Substring(0, 8);

    public object Add(string url)
    {
        var m = Regex.Match(url ?? "", @"^https?://(?:www\.)?e-hentai\.org/g/(\d+)/([0-9a-f]+)/?(?:\?.*)?$", RegexOptions.IgnoreCase);
        if (!m.Success) throw new InvalidOperationException("目前只支持 E-Hentai 画廊地址：https://e-hentai.org/g/数字/哈希/");
        string gid = m.Groups[1].Value;
        string norm = $"https://e-hentai.org/g/{gid}/{m.Groups[2].Value}/";
        lock (_lock)
        {
            var ex = _jobs.FirstOrDefault(j => j.Gid == gid);
            if (ex != null)
            {
                if (ex.Status is "paused" or "error") { ex.Status = "queued"; ex.Message = ""; _signal.Release(); }
                else if (ex.Status == "done") throw new InvalidOperationException("这本已经下载完成；如需重新下载，请先移除这条记录。");
                return Dto(ex);
            }
            var j = new Job { Id = NewId(), Url = norm, Gid = gid, Title = norm, Status = "queued" };
            _jobs.Add(j);
            _signal.Release();
            return Dto(j);
        }
    }

    public void Pause(string id)
    {
        lock (_lock)
        {
            var j = _jobs.FirstOrDefault(x => x.Id == id);
            if (j == null) return;
            if (j.Status is "running" or "waiting") { j.Message = "正在暂停…"; j.Cts?.Cancel(); }
            else if (j.Status == "queued") { j.Status = "paused"; j.Message = "已暂停"; }
        }
    }

    public void Resume(string id)
    {
        lock (_lock)
        {
            var j = _jobs.FirstOrDefault(x => x.Id == id);
            if (j == null || j.Status is not ("paused" or "error")) return;
            j.Status = "queued"; j.Message = "";
            _signal.Release();
        }
    }

    public bool Remove(string id)
    {
        lock (_lock)
        {
            var j = _jobs.FirstOrDefault(x => x.Id == id);
            if (j == null || j.Status is "running" or "waiting") return false;
            _jobs.Remove(j);
            if (j.Status != "done")
            {
                try { Directory.Delete(Path.Combine(AppSettings.Current.SaveDir, ".work", j.Gid), true); } catch { }
            }
            return true;
        }
    }

    public object Snapshot()
    {
        lock (_lock) return _jobs.Select(Dto).ToList();
    }

    static object Dto(Job j) => new { id = j.Id, url = j.Url, title = j.Title, done = j.Done, total = j.Total, status = j.Status, message = j.Message, output = j.Output };

    public List<string> Logs(int n)
    {
        lock (_logs) return _logs.TakeLast(n).ToList();
    }

    void Log(Job j, string msg)
    {
        lock (_logs)
        {
            _logs.Enqueue($"[{DateTime.Now:HH:mm:ss}] [{j.Gid}] {msg}");
            while (_logs.Count > 500) _logs.Dequeue();
        }
    }

    async Task Loop()
    {
        while (true)
        {
            await _signal.WaitAsync();
            Job j;
            lock (_lock) j = _jobs.FirstOrDefault(x => x.Status == "queued");
            if (j == null) continue;
            await Run(j);
        }
    }

    async Task Run(Job j)
    {
        j.Cts = new CancellationTokenSource();
        j.Status = "running";
        j.Message = "";
        while (true)
        {
            var settings = AppSettings.Current;
            try
            {
                var dl = new Downloader(settings, msg => Log(j, msg), (d, t, title) => { j.Done = d; j.Total = t; j.Title = title; });
                j.Output = await dl.RunAsync(j.Url, j.Cts.Token);
                j.Status = "done";
                j.Message = "已生成：" + Path.GetFileName(j.Output);
                Log(j, "完成 ✔ " + j.Output);
                break;
            }
            catch (OperationCanceledException)
            {
                j.Status = "paused"; j.Message = "已暂停，进度已保存";
                Log(j, "已暂停，进度已保存。");
                break;
            }
            catch (RateLimitException ex)
            {
                int mins = settings.AutoResumeMinutes;
                Log(j, "⚠ " + ex.Message);
                if (mins > 0)
                {
                    j.Status = "waiting";
                    j.Message = $"触发限流，{mins} 分钟后自动继续";
                    Log(j, j.Message);
                    try { await Task.Delay(TimeSpan.FromMinutes(mins), j.Cts.Token); }
                    catch (OperationCanceledException) { j.Status = "paused"; j.Message = "已暂停，进度已保存"; break; }
                    j.Status = "running"; j.Message = "";
                    continue;
                }
                j.Status = "paused";
                j.Message = "触发限流，已暂停；稍后手动继续";
                break;
            }
            catch (Exception ex)
            {
                j.Status = "error"; j.Message = ex.Message;
                Log(j, "✘ " + ex.Message);
                break;
            }
        }
        j.Cts?.Dispose();
        j.Cts = null;
    }
}

// ───────────────────────── 下载器 ─────────────────────────

class Downloader
{
    readonly AppSettings S;
    readonly Action<string> Log;
    readonly Action<int, int, string> Progress;

    public Downloader(AppSettings s, Action<string> log, Action<int, int, string> progress)
    {
        S = s; Log = log; Progress = progress;
    }

    public async Task<string> RunAsync(string url, CancellationToken ct)
    {
        var m = Regex.Match(url, @"/g/(\d+)/([0-9a-f]+)", RegexOptions.IgnoreCase);
        if (!m.Success) throw new InvalidOperationException("地址格式不对。");
        string gid = m.Groups[1].Value, token = m.Groups[2].Value;
        string galleryUrl = $"https://e-hentai.org/g/{gid}/{token}/";

        string work = Path.Combine(S.SaveDir, ".work", gid);
        Directory.CreateDirectory(work);
        string statePath = Path.Combine(work, "state.json");

        WorkState st = null;
        if (File.Exists(statePath))
        {
            try { st = JsonSerializer.Deserialize<WorkState>(File.ReadAllText(statePath), Json.Opt); } catch { st = null; }
            if (st?.Meta != null && st.Meta.Total > 0 && st.Meta.PageLinks.Count == st.Meta.Total)
                Log($"发现未完成的进度：{CountDone(st, work)}/{st.Meta.Total}，将继续下载。");
            else st = null;
        }

        bool needBrowser = st == null || CountDone(st, work) < st.Meta.Total;
        if (needBrowser)
        {
            using var pw = await Playwright.CreateAsync();
            await using var browser = await pw.Chromium.LaunchAsync(new BrowserTypeLaunchOptions
            {
                Headless = true,
                Args = new[] { "--no-sandbox", "--disable-dev-shm-usage" }
            });
            var ctx = await browser.NewContextAsync(new BrowserNewContextOptions
            {
                Locale = "en-US",
                UserAgent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                ViewportSize = new ViewportSize { Width = 1280, Height = 900 }
            });
            var page = await ctx.NewPageAsync();

            if (st == null)
            {
                Log("读取画廊信息 …");
                var meta = await FetchMeta(page, galleryUrl, gid, ct);
                st = new WorkState { Meta = meta };
                File.WriteAllText(statePath, JsonSerializer.Serialize(st, Json.Opt));
                Log($"标题：{meta.Title}　共 {meta.Total} 页");
            }

            var meta2 = st.Meta;
            Progress(CountDone(st, work), meta2.Total, meta2.Title);

            for (int i = 1; i <= meta2.Total; i++)
            {
                if (st.Files.TryGetValue(i, out var existing) && File.Exists(Path.Combine(work, existing))) continue;
                ct.ThrowIfCancellationRequested();

                var (file, name) = await FetchPage(page, ctx, meta2.PageLinks[i - 1], i, work);
                st.Files[i] = file;
                st.Names[i] = name;
                File.WriteAllText(statePath, JsonSerializer.Serialize(st, Json.Opt));
                int done = CountDone(st, work);
                Progress(done, meta2.Total, meta2.Title);
                Log($"[{done}/{meta2.Total}] {name}");

                if (i < meta2.Total) await Delay(ct);
            }
        }

        Progress(st.Meta.Total, st.Meta.Total, st.Meta.Title);
        Log("全部页面已下载，开始打包 CBX …");
        string cbx = await Task.Run(() => Package(st, work));
        Log("打包并校验通过：" + cbx);

        if (S.DeleteTemp)
        {
            try
            {
                Directory.Delete(work, true);
                string root = Path.Combine(S.SaveDir, ".work");
                if (Directory.Exists(root) && !Directory.EnumerateFileSystemEntries(root).Any()) Directory.Delete(root);
                Log("已删除临时图片。");
            }
            catch (Exception ex) { Log("临时目录未能删除：" + ex.Message); }
        }
        return cbx;
    }

    static int CountDone(WorkState st, string work) =>
        st.Files.Count(kv => File.Exists(Path.Combine(work, kv.Value)));

    Task Delay(CancellationToken ct) =>
        Task.Delay(Random.Shared.Next(S.MinDelay * 1000, S.MaxDelay * 1000 + 1), ct);

    static void CheckBlocked(string html)
    {
        string h = html.ToLowerInvariant();
        if (h.Contains("temporarily banned"))
            throw new RateLimitException("IP 被临时封禁，需要等待一段时间。");
        if (h.Contains("exceeded your image viewing limit") || h.Contains("image viewing limit"))
            throw new RateLimitException("已达到图片浏览配额。");
    }

    async Task<GalleryMeta> FetchMeta(IPage page, string url, string gid, CancellationToken ct)
    {
        const string js = @"() => {
            const t = s => { const e = document.querySelector(s); return e ? e.textContent.trim() : ''; };
            const rows = {};
            document.querySelectorAll('#gdd tr').forEach(tr => {
                const a = tr.querySelector('.gdt1'), b = tr.querySelector('.gdt2');
                if (a && b) rows[a.textContent.replace(':', '').trim()] = b.textContent.trim();
            });
            const tags = [...document.querySelectorAll('#taglist a')].map(a => (a.id || '').replace(/^ta_/, '').replace(/_/g, ' ')).filter(x => x);
            const links = [...document.querySelectorAll('#gdt a')].map(a => a.href).filter(h => h.includes('/s/'));
            return JSON.stringify({ title: t('#gn') || t('#gj'), category: t('#gdc'), rows, tags, links });
        }";

        await page.GotoAsync(url + "?nw=always", new PageGotoOptions { WaitUntil = WaitUntilState.DOMContentLoaded });
        CheckBlocked(await page.ContentAsync());
        var first = JsonSerializer.Deserialize<Scrape>(await page.EvaluateAsync<string>(js), Json.Opt);
        if (first == null || first.Links.Count == 0 || string.IsNullOrEmpty(first.Title))
            throw new InvalidOperationException("画廊不可用或地址有误（可能需要登录才能查看）。");

        int total = 0;
        if (first.Rows.TryGetValue("Length", out var len))
        {
            var mm = Regex.Match(len, @"\d+");
            if (mm.Success) total = int.Parse(mm.Value);
        }
        if (total <= 0) throw new InvalidOperationException("无法读取页数。");

        var links = new List<string>(first.Links);
        Log($"目录第 1 页：{first.Links.Count} 个链接，共需 {total} 个。");
        int perPage = Math.Max(1, first.Links.Count);
        int maxP = (total + perPage - 1) / perPage;
        for (int p = 1; links.Count < total && p <= maxP + 2; p++)
        {
            ct.ThrowIfCancellationRequested();
            await Delay(ct);

            List<string> added = null;
            for (int attempt = 1; attempt <= 3; attempt++)
            {
                string target = attempt == 1 ? $"{url}?p={p}" : $"{url}?p={p}&nw=always";
                await page.GotoAsync(target, new PageGotoOptions { WaitUntil = WaitUntilState.Load });
                string html = await page.ContentAsync();
                CheckBlocked(html);
                try { await page.WaitForSelectorAsync("#gdt a", new PageWaitForSelectorOptions { Timeout = 8000 }); } catch { }

                var more = await page.EvaluateAsync<string[]>(
                    "() => [...document.querySelectorAll('#gdt a')].map(a => a.href).filter(h => h.includes('/s/'))");
                added = (more ?? Array.Empty<string>()).Where(l => !links.Contains(l)).ToList();
                Log($"目录第 {p + 1} 页（尝试 {attempt}）：读到 {more?.Length ?? 0} 个，新增 {added.Count} 个。");
                if (added.Count > 0) break;

                try
                {
                    string dir = Path.Combine(Cfg.ConfigDir, "debug");
                    Directory.CreateDirectory(dir);
                    string dbg = Path.Combine(dir, $"gallery_{gid}_p{p}_{attempt}.html");
                    File.WriteAllText(dbg, $"<!-- {page.Url} -->\n" + html);
                    Log("已保存诊断文件：" + dbg);
                }
                catch { }
                await Task.Delay(4000 * attempt, ct);
            }
            if (added == null || added.Count == 0) break;
            links.AddRange(added);
        }
        if (links.Count != total)
            throw new InvalidOperationException($"页面链接数量（{links.Count}）与页数（{total}）不一致，已中止。请把日志发给我。");

        first.Rows.TryGetValue("Posted", out var posted);
        first.Rows.TryGetValue("Language", out var lang);
        return new GalleryMeta
        {
            Url = url,
            Gid = gid,
            Title = first.Title,
            Category = first.Category,
            Posted = posted ?? "",
            Language = (lang ?? "").Split(' ', StringSplitOptions.RemoveEmptyEntries).FirstOrDefault()?.ToLowerInvariant() ?? "",
            Total = total,
            Tags = first.Tags,
            PageLinks = links
        };
    }

    async Task<(string file, string name)> FetchPage(IPage page, IBrowserContext ctx, string link, int index, string work)
    {
        Exception last = null;
        for (int attempt = 1; attempt <= 3; attempt++)
        {
            try
            {
                await page.GotoAsync(link, new PageGotoOptions { WaitUntil = WaitUntilState.DOMContentLoaded });
                CheckBlocked(await page.ContentAsync());

                var info = await page.EvaluateAsync<string[]>(
                    "() => { const i = document.querySelector('#img'); if (!i) return null; const n = document.querySelector('#i4 > div'); return [i.src, n ? n.textContent.trim() : '']; }");
                if (info == null) throw new InvalidOperationException("页面里没有找到图片元素。");
                if (info[0].Contains("/509.") || info[0].EndsWith("509.gif", StringComparison.OrdinalIgnoreCase))
                    throw new RateLimitException("站点返回了限流图片（509）。");

                var resp = await ctx.APIRequest.GetAsync(info[0], new APIRequestContextOptions
                {
                    Headers = new Dictionary<string, string> { ["Referer"] = link },
                    Timeout = 60000
                });
                if (!resp.Ok) throw new InvalidOperationException("图片请求失败：HTTP " + resp.Status);
                var bytes = await resp.BodyAsync();
                if (bytes.Length < 100) throw new InvalidOperationException("图片数据异常（过小）。");

                resp.Headers.TryGetValue("content-type", out var ctype);
                string ext = ExtFromType(ctype) ?? ExtFromUrl(info[0]) ?? "jpg";
                string file = $"{index:D6}.{ext}";
                File.WriteAllBytes(Path.Combine(work, file), bytes);

                string name = info[1].Split(new[] { " :: " }, StringSplitOptions.None)[0].Trim();
                if (name.Length == 0) name = file;
                return (file, name);
            }
            catch (RateLimitException) { throw; }
            catch (Exception ex)
            {
                last = ex;
                Log($"第 {index} 页第 {attempt} 次尝试失败：{ex.Message}");
                if (attempt < 3) await Task.Delay(3000 * attempt);
            }
        }
        throw new InvalidOperationException($"第 {index} 页连续失败，已停止（进度已保存）：{last?.Message}");
    }

    static string ExtFromType(string ct)
    {
        if (string.IsNullOrEmpty(ct)) return null;
        ct = ct.ToLowerInvariant();
        if (ct.Contains("jpeg") || ct.Contains("jpg")) return "jpg";
        if (ct.Contains("png")) return "png";
        if (ct.Contains("gif")) return "gif";
        if (ct.Contains("webp")) return "webp";
        return null;
    }

    static string ExtFromUrl(string url)
    {
        try
        {
            string e = Path.GetExtension(new Uri(url).AbsolutePath).TrimStart('.').ToLowerInvariant();
            if (e == "jpeg") e = "jpg";
            return e is "jpg" or "png" or "gif" or "webp" ? e : null;
        }
        catch { return null; }
    }

    // ───────────────────────── CBX 打包 ─────────────────────────

    string Package(WorkState st, string work)
    {
        var meta = st.Meta;
        string baseName = Sanitize(meta.Title, meta.Gid);
        string final = Path.Combine(S.SaveDir, baseName + ".cbx");
        if (File.Exists(final)) final = Path.Combine(S.SaveDir, $"{baseName} ({meta.Gid}).cbx");
        string tmp = final + ".part";

        var pageFiles = new List<(int n, string src, string ext, string orig)>();
        for (int i = 1; i <= meta.Total; i++)
        {
            if (!st.Files.TryGetValue(i, out var f) || !File.Exists(Path.Combine(work, f)))
                throw new InvalidOperationException($"缺少第 {i} 页，不能打包。");
            string ext = Path.GetExtension(f).TrimStart('.').ToLowerInvariant();
            st.Names.TryGetValue(i, out var orig);
            pageFiles.Add((i, Path.Combine(work, f), ext, string.IsNullOrEmpty(orig) ? f : orig));
        }

        var pages = new List<Dictionary<string, object>>();
        foreach (var p in pageFiles)
        {
            var (w, h, anim) = ImageInfo.Read(p.src, p.ext);
            pages.Add(new Dictionary<string, object>
            {
                ["number"] = p.n,
                ["path"] = $"pages/{p.n:D6}.{p.ext}",
                ["original_name"] = p.orig,
                ["format"] = p.ext,
                ["width"] = w,
                ["height"] = h,
                ["size"] = new FileInfo(p.src).Length,
                ["animated"] = anim
            });
        }

        var manifest = BuildManifest(meta, Guid.NewGuid().ToString(), pageFiles.Select(p => p.ext).Distinct().ToList());
        var index = new Dictionary<string, object> { ["index_version"] = 1, ["pages"] = pages };
        byte[] cover = ImageInfo.MakeCover(pageFiles[0].src);
        if (cover == null) Log("封面生成失败，将不含 cover.jpg。");

        var jsonOpt = new JsonSerializerOptions { WriteIndented = true, Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping };
        try
        {
            using (var fs = new FileStream(tmp, FileMode.Create, FileAccess.ReadWrite))
            using (var zip = new ZipArchive(fs, ZipArchiveMode.Create))
            {
                WriteBytes(zip, "manifest.json", JsonSerializer.SerializeToUtf8Bytes(manifest, jsonOpt), CompressionLevel.Optimal);
                WriteBytes(zip, "index.json", JsonSerializer.SerializeToUtf8Bytes(index, jsonOpt), CompressionLevel.Optimal);
                if (cover != null) WriteBytes(zip, "cover.jpg", cover, CompressionLevel.NoCompression);
                foreach (var p in pageFiles)
                {
                    var e = zip.CreateEntry($"pages/{p.n:D6}.{p.ext}", CompressionLevel.NoCompression);
                    using var es = e.Open();
                    using var src = File.OpenRead(p.src);
                    src.CopyTo(es);
                }
            }

            Validate(tmp, meta.Total, pageFiles.Select(p => (p.n, p.src, p.ext)).ToList());
            File.Move(tmp, final);
            return final;
        }
        catch
        {
            try { if (File.Exists(tmp)) File.Delete(tmp); } catch { }
            throw;
        }
    }

    static void WriteBytes(ZipArchive zip, string name, byte[] data, CompressionLevel level)
    {
        var e = zip.CreateEntry(name, level);
        using var s = e.Open();
        s.Write(data, 0, data.Length);
    }

    static Dictionary<string, object> BuildManifest(GalleryMeta m, string comicId, List<string> formats)
    {
        string writer = string.Join(", ", m.Tags.Where(t => t.StartsWith("artist:")).Select(t => t.Substring(7)));
        var chars = m.Tags.Where(t => t.StartsWith("character:")).Select(t => t.Substring(10)).ToList();
        var tags = m.Tags.Where(t => !t.StartsWith("character:") && !t.StartsWith("artist:") && !t.StartsWith("language:")).ToList();

        // Never invent a publication date when the source page does not provide one.
        string date = Regex.Match(m.Posted ?? "", @"\d{4}-\d{2}-\d{2}").Value;

        var langMap = new Dictionary<string, string>
        {
            ["japanese"] = "ja", ["chinese"] = "zh", ["english"] = "en", ["korean"] = "ko", ["french"] = "fr",
            ["german"] = "de", ["spanish"] = "es", ["russian"] = "ru", ["thai"] = "th", ["vietnamese"] = "vi",
            ["italian"] = "it", ["portuguese"] = "pt"
        };
        langMap.TryGetValue(m.Language ?? "", out var iso);

        string now = DateTime.UtcNow.ToString("yyyy-MM-dd'T'HH:mm:ss") + "+00:00";
        return new Dictionary<string, object>
        {
            ["format"] = "CBX",
            ["schema_version"] = 1,
            ["comic_id"] = comicId,
            ["display_name"] = m.Title,
            ["title"] = m.Title,
            ["series"] = "",
            ["custom_name"] = m.Title,
            ["number"] = "",
            ["summary"] = "",
            ["writer"] = writer,
            ["source"] = m.Url,
            ["date"] = date,
            ["language_iso"] = iso ?? "",
            ["image_formats"] = formats,
            // The source scraper does not reliably establish an age rating; leave it unknown.
            ["age_rating"] = "",
            ["black_and_white"] = null,
            ["reading_direction"] = "rtl",
            ["page_count"] = m.Total,
            ["characters"] = chars,
            ["genres"] = string.IsNullOrEmpty(m.Category) ? new List<string>() : new List<string> { m.Category },
            ["tags"] = tags,
            ["web"] = m.Url,
            ["created_at"] = now,
            ["updated_at"] = now
        };
    }

    /// <summary>按规范第 7 节校验；并把每页与源文件做 SHA-256 比对，保证数据无损。</summary>
    static void Validate(string path, int expected, List<(int n, string src, string ext)> pages)
    {
        using var zip = ZipFile.OpenRead(path);
        var me = zip.GetEntry("manifest.json") ?? throw new InvalidDataException("缺少 manifest.json");
        var ie = zip.GetEntry("index.json") ?? throw new InvalidDataException("缺少 index.json");

        JsonDocument man, idx;
        using (var s = me.Open()) man = JsonDocument.Parse(s);
        using (var s = ie.Open()) idx = JsonDocument.Parse(s);
        using (man)
        using (idx)
        {
            var mr = man.RootElement;
            if (mr.GetProperty("format").GetString() != "CBX") throw new InvalidDataException("format 不是 CBX");
            if (mr.GetProperty("schema_version").GetInt32() != 1) throw new InvalidDataException("schema_version 不受支持");
            if (!Guid.TryParse(mr.GetProperty("comic_id").GetString(), out _)) throw new InvalidDataException("comic_id 不是有效 UUID");

            var arr = idx.RootElement.GetProperty("pages");
            int count = arr.GetArrayLength();
            if (count == 0) throw new InvalidDataException("pages 为空");
            if (count != expected || mr.GetProperty("page_count").GetInt32() != count)
                throw new InvalidDataException("page_count 与页面索引数量不一致");

            int n = 0;
            foreach (var p in arr.EnumerateArray())
            {
                n++;
                if (p.GetProperty("number").GetInt32() != n) throw new InvalidDataException("页面编号不连续");
                string pp = p.GetProperty("path").GetString() ?? "";
                if (!pp.StartsWith("pages/") || pp.Contains("..") || pp.Contains('\\') || pp.StartsWith("/"))
                    throw new InvalidDataException("非法页面路径：" + pp);
                var entry = zip.GetEntry(pp) ?? throw new InvalidDataException("页面不存在：" + pp);

                var src = pages[n - 1].src;
                if (entry.Length != new FileInfo(src).Length) throw new InvalidDataException("页面大小不一致：" + pp);
                using var a = entry.Open();
                using var b = File.OpenRead(src);
                if (!SHA256.HashData(a).AsSpan().SequenceEqual(SHA256.HashData(b)))
                    throw new InvalidDataException("页面内容校验失败：" + pp);
            }
        }
    }

    static string Sanitize(string title, string gid)
    {
        var sb = new StringBuilder();
        var bad = Path.GetInvalidFileNameChars();
        foreach (char c in title) sb.Append(bad.Contains(c) ? '_' : c);
        string s = sb.ToString().Trim().TrimEnd('.', ' ');
        if (s.Length > 120) s = s.Substring(0, 120).TrimEnd('.', ' ');
        return s.Length == 0 ? gid : s;
    }
}

// ───────────────────────── 图片信息 / 封面（SkiaSharp，跨平台） ─────────────────────────

static class ImageInfo
{
    public static (int w, int h, bool anim) Read(string path, string ext)
    {
        try
        {
            using var fs = File.OpenRead(path);
            switch (ext)
            {
                case "png":
                    {
                        var head = new byte[(int)Math.Min(fs.Length, 4096)];
                        fs.Read(head, 0, head.Length);
                        bool anim = Encoding.ASCII.GetString(head).Contains("acTL");
                        return (BE32(head, 16), BE32(head, 20), anim);
                    }
                case "gif":
                    {
                        var head = new byte[(int)Math.Min(fs.Length, 1 << 20)];
                        fs.Read(head, 0, head.Length);
                        bool anim = Encoding.ASCII.GetString(head).Contains("NETSCAPE2.0");
                        return (head[6] | head[7] << 8, head[8] | head[9] << 8, anim);
                    }
                case "jpg":
                    {
                        fs.Position = 2;
                        while (fs.Position < fs.Length)
                        {
                            if (fs.ReadByte() != 0xFF) continue;
                            int m;
                            do { m = fs.ReadByte(); } while (m == 0xFF);
                            if (m < 0) break;
                            if (m == 0xD8 || m == 0x01 || (m >= 0xD0 && m <= 0xD7)) continue;
                            int len = (fs.ReadByte() << 8) | fs.ReadByte();
                            if (m >= 0xC0 && m <= 0xCF && m != 0xC4 && m != 0xC8 && m != 0xCC)
                            {
                                fs.ReadByte();
                                int h = (fs.ReadByte() << 8) | fs.ReadByte();
                                int w = (fs.ReadByte() << 8) | fs.ReadByte();
                                return (w, h, false);
                            }
                            fs.Position += len - 2;
                        }
                        break;
                    }
                case "webp":
                    {
                        var b = new byte[32];
                        fs.Read(b, 0, 32);
                        string fourcc = Encoding.ASCII.GetString(b, 12, 4);
                        if (fourcc == "VP8X")
                            return ((b[24] | b[25] << 8 | b[26] << 16) + 1, (b[27] | b[28] << 8 | b[29] << 16) + 1, (b[20] & 0x02) != 0);
                        if (fourcc == "VP8L")
                        {
                            uint bits = (uint)(b[21] | b[22] << 8 | b[23] << 16 | b[24] << 24);
                            return ((int)(bits & 0x3FFF) + 1, (int)((bits >> 14) & 0x3FFF) + 1, false);
                        }
                        if (fourcc == "VP8 ")
                            return ((b[26] | b[27] << 8) & 0x3FFF, (b[28] | b[29] << 8) & 0x3FFF, false);
                        break;
                    }
            }
        }
        catch { }
        return (0, 0, false);
    }

    static int BE32(byte[] b, int o) => (b[o] << 24) | (b[o + 1] << 16) | (b[o + 2] << 8) | b[o + 3];

    /// <summary>规范第 5 节：方向校正 → RGB → 限制在 600×800 → JPEG 质量 88。</summary>
    public static byte[] MakeCover(string path)
    {
        try
        {
            using var codec = SKCodec.Create(path);
            if (codec == null) return null;
            var origin = codec.EncodedOrigin;
            using var bmp = SKBitmap.Decode(codec);
            if (bmp == null) return null;

            int rot = origin switch
            {
                SKEncodedOrigin.BottomRight => 180,
                SKEncodedOrigin.RightTop => 90,
                SKEncodedOrigin.LeftBottom => 270,
                _ => 0
            };
            bool swap = rot == 90 || rot == 270;
            int sw = swap ? bmp.Height : bmp.Width;
            int sh = swap ? bmp.Width : bmp.Height;
            double scale = Math.Min(1.0, Math.Min(600.0 / sw, 800.0 / sh));
            int nw = Math.Max(1, (int)Math.Round(sw * scale));
            int nh = Math.Max(1, (int)Math.Round(sh * scale));

            using var surface = SKSurface.Create(new SKImageInfo(nw, nh, SKColorType.Rgba8888, SKAlphaType.Opaque));
            var c = surface.Canvas;
            c.Clear(SKColors.White);
            c.Translate(nw / 2f, nh / 2f);
            c.RotateDegrees(rot);
            float dw = swap ? nh : nw, dh = swap ? nw : nh;
            using var paint = new SKPaint { FilterQuality = SKFilterQuality.High, IsAntialias = true };
            c.DrawBitmap(bmp, new SKRect(-dw / 2f, -dh / 2f, dw / 2f, dh / 2f), paint);

            using var img = surface.Snapshot();
            using var data = img.Encode(SKEncodedImageFormat.Jpeg, 88);
            return data?.ToArray();
        }
        catch { return null; }
    }
}
