<?php
$site_page = ['components' => true, 'css' => ['/assets/css/pages/extras-fake-updates.css']];
require $_SERVER['DOCUMENT_ROOT'] . '/includes/bootstrap.php';

// folder => name; each folder has update.html and crash.html, previews in /media/fake-updates/<folder>-<screen>.jpeg
$fu_systems = ['windows7' => 'Windows 7', 'windows8' => 'Windows 8', 'windows10' => 'Windows 10', 'windows11' => 'Windows 11', 'mac' => 'Mac', 'linux' => 'Linux'];
$fu_screens = ['update' => 'Update screen', 'crash' => 'Crash screen'];
?>
<!DOCTYPE html>
<html lang="en">

<head>
    <?php page_head(); ?>
</head>

<body>
    <?php site_header(); ?>

    <main class="page" id="main">
        <?= site_breadcrumbs(site_current_path()) ?>
        <h1 class="page-title">Fake PC Updates and Crashes</h1>
        <p class="page-lede">Open one, click anywhere to go full screen, and the percentage creeps up but never reaches 100.</p>

        <?php foreach ($fu_systems as $dir => $name): ?>
            <h2 class="sec-h"><?= h($name) ?></h2>
            <div class="fu-grid">
                <?php foreach ($fu_screens as $screen => $label): ?>
                    <a class="fu-card" href="/extras/fake-updates/<?= $dir ?>/<?= $screen ?>.html">
                        <img src="/media/fake-updates/<?= $dir ?>-<?= $screen ?>.jpeg" width="1280" height="720" alt="" loading="lazy" decoding="async">
                        <span><?= $label ?></span>
                    </a>
                <?php endforeach; ?>
            </div>
        <?php endforeach; ?>
    </main>

    <?php site_footer(null, false); ?>
</body>

</html>
