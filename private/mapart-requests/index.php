<?php
// Map art requests (/shop/mapart/requests/ → here via the root .htaccess, so /private/'s password applies).
// Lists the requests request.php saved in shop/mapart/data/<id>/ and lets the owner deny them or mark them complete;
// the choice is stored in that request's request.json ("status", "closed"). Closed ones stay listed below and can reopen.
header('X-Robots-Tag: noindex, nofollow');
$base = dirname(__DIR__, 2) . '/shop/mapart/data';
$h = function ($s) { return htmlspecialchars((string)$s, ENT_QUOTES, 'UTF-8'); };
$n = function ($v) { return number_format((float)$v); };

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    // same-site form posts only
    $from = parse_url($_SERVER['HTTP_ORIGIN'] ?? $_SERVER['HTTP_REFERER'] ?? '', PHP_URL_HOST);
    $id = (string)($_POST['id'] ?? ''); $act = (string)($_POST['act'] ?? '');
    $file = "$base/$id/request.json";
    if ($from && preg_replace('/^www\./', '', $from) === 'craftyplayz.com' && preg_match('/^[0-9a-f]{16}$/', $id) && in_array($act, ['denied', 'complete', 'open'], true) && is_file($file)) {
        $r = json_decode((string)file_get_contents($file), true);
        if (is_array($r)) {
            if ($act === 'open') unset($r['status'], $r['closed']); else { $r['status'] = $act; $r['closed'] = time(); }
            file_put_contents("$file.tmp", json_encode($r)) && rename("$file.tmp", $file);
        }
    }
    header('Location: /shop/mapart/requests/', true, 303);
    exit;
}

$all = [];
foreach (glob("$base/*/request.json") ?: [] as $f) {
    $r = json_decode((string)@file_get_contents($f), true);
    if (!is_array($r)) continue;
    $r['id'] = basename(dirname($f));
    $all[] = $r;
}
usort($all, function ($a, $b) { return ($b['time'] ?? 0) <=> ($a['time'] ?? 0); });
$open = array_values(array_filter($all, function ($r) { return empty($r['status']); }));
$closed = array_values(array_filter($all, function ($r) { return !empty($r['status']); }));
$when = function ($t) { return gmdate('j M Y, H:i', (int)$t) . ' UTC'; };
$card = function ($r, $isOpen) use ($h, $n, $when) {
    [$w, $hh] = $r['size'] ?? [1, 1];
    $view = '/shop/mapart/view.php?id=' . $r['id'];
    ob_start(); ?>
    <li class="req">
      <a class="pic" href="<?= $h($view) ?>"><img src="<?= $h($view) ?>&amp;f=png" alt="Map art for <?= $h($r['mc'] ?? '') ?>" width="<?= 128 * $w ?>" height="<?= 128 * $hh ?>" loading="lazy"></a>
      <div class="info">
        <h3><a href="<?= $h($view) ?>"><?= $h($r['mc'] ?? '?') ?></a><?php if (!$isOpen): ?> <span class="tag <?= $h($r['status']) ?>"><?= $r['status'] === 'denied' ? 'Denied' : 'Complete' ?></span><?php endif ?></h3>
        <dl class="bd">
          <dt>Discord</dt><dd><?= ($r['discord'] ?? '') !== '' ? $h($r['discord']) : 'not given' ?></dd>
          <dt>Size</dt><dd><?= (int)$w ?> × <?= (int)$hh ?> map<?= $w * $hh > 1 ? 's' : '' ?></dd>
          <dt>Items</dt><dd><?= $n($r['items'] ?? 0) ?></dd>
          <dt class="tot">Price</dt><dd class="tot"><?= $n($r['price'] ?? 0) ?> diamonds (deposit <?= $n($r['deposit'] ?? 0) ?>)</dd>
          <dt>Sent</dt><dd><?= $h($when($r['time'] ?? 0)) ?></dd>
          <?php if (!$isOpen): ?><dt>Closed</dt><dd><?= $h($when($r['closed'] ?? 0)) ?></dd><?php endif ?>
        </dl>
        <?php if (($r['notes'] ?? '') !== ''): ?><p class="notes"><?= $h($r['notes']) ?></p><?php endif ?>
        <form method="post" class="acts">
          <input type="hidden" name="id" value="<?= $h($r['id']) ?>">
          <?php if ($isOpen): ?>
          <button class="btn done" name="act" value="complete">Mark complete</button>
          <button class="btn deny" name="act" value="denied" onclick="return confirm('Deny this request from <?= $h(addslashes($r['mc'] ?? '')) ?>?')">Deny</button>
          <?php else: ?>
          <button class="btn" name="act" value="open">Reopen</button>
          <?php endif ?>
          <a class="btn" href="<?= $h($view) ?>">Open request</a>
        </form>
      </div>
    </li>
    <?php return ob_get_clean();
};
?><!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>Map art requests · Castle Crafty</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Cinzel:wght@500;700&family=Cormorant+Garamond:wght@500;600&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/shop/mapart/mapart.css?v=1">
<style>
.reqs{list-style:none;margin:16px 0 0;padding:0;display:grid;gap:16px}
.req{display:grid;grid-template-columns:minmax(0,260px) minmax(0,1fr);gap:16px;padding:14px;background:#050507;border:1px solid #23232b;border-radius:3px}
.req .pic img{display:block;width:100%;height:auto;image-rendering:pixelated;border:4px solid #6b4a2a;background:repeating-conic-gradient(#2c2c35 0 25%,#1a1a21 0 50%) 0 0/16px 16px}
.req h3{font-size:1.15rem;margin:0 0 8px}.req h3 a{color:#f0e6d0;text-decoration:none}
.req .notes{white-space:pre-wrap;overflow-wrap:anywhere;padding:8px 10px;background:#0b0b10;border:1px solid #23232b;border-radius:3px;margin:0 0 10px}
.acts{display:flex;flex-wrap:wrap;gap:8px}.acts .btn{text-decoration:none}
.btn.done{border-color:#4f8a3a;color:#9fd88a}.btn.deny{border-color:#8e2a22;color:#ff9a86}
.tag{font:500 .7rem Inter,sans-serif;padding:2px 8px;border-radius:10px;vertical-align:middle}.tag.complete{background:#1f3a18;color:#9fd88a}.tag.denied{background:#3a1512;color:#ff9a86}
details.closed summary{cursor:pointer;margin:24px 0 0;font:500 .9rem Cinzel,serif;letter-spacing:.12em;text-transform:uppercase;color:#9a8f7a}
.empty{color:var(--dim)}
@media (max-width:640px){.req{grid-template-columns:minmax(0,1fr)}}
</style>
</head>
<body>
<div class="tower">
  <header class="top"><p class="kicker"><a href="/shop/">Castle Crafty</a> · <a href="/shop/mapart/">Map art</a></p><h1>Map art requests</h1>
  <p class="lead"><?= count($open) ?> active<?= $closed ? ' · ' . count($closed) . ' closed' : '' ?></p></header>
  <main>
    <?php if ($open): ?><ul class="reqs"><?php foreach ($open as $r) echo $card($r, true); ?></ul>
    <?php else: ?><p class="empty">No active requests. New ones from the quote page show up here and in Discord.</p><?php endif ?>
    <?php if ($closed): ?><details class="closed"><summary>Closed (<?= count($closed) ?>)</summary><ul class="reqs"><?php foreach ($closed as $r) echo $card($r, false); ?></ul></details><?php endif ?>
  </main>
  <footer><a href="/shop/mapart/">Map art quotes</a> · <a href="/shop/admin/">Shop admin</a></footer>
</div>
</body>
</html>
