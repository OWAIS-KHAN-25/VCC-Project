<?php
session_start();

// agar user already login hai to dashboard par bhejo
if(isset($_SESSION['id'])){
    header("Location: dashboard.php");
    exit();
} else {
    header("Location: login.php");
    exit();
}
?>