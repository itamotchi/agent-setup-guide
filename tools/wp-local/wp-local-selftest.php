<?php
/**
 * wp-local self-test. With the site running, and with the folder this
 * file is installed in as the working directory (eval-file takes a file
 * under the working directory alone):
 *   wp-local <site> eval-file wp-local-selftest.php
 * Part of wp-local (README.md beside this file): not edited where it is
 * installed, changed in the tool's master alone.
 */

printf( "PHP        %s (%s)\n", PHP_VERSION, PHP_BINARY );
printf( "WordPress  %s at %s\n", get_bloginfo( 'version' ), ABSPATH );
printf( "siteurl    %s\n", get_option( 'siteurl' ) );
printf( "home       %s\n", get_option( 'home' ) );
printf( "theme      %s -> %s\n", get_stylesheet(), realpath( get_stylesheet_directory() ) );
printf( "http block %s\n", defined( 'WP_HTTP_BLOCK_EXTERNAL' ) && WP_HTTP_BLOCK_EXTERNAL ? 'on' : 'OFF' );
printf( "cron spawn %s\n", defined( 'DISABLE_WP_CRON' ) && DISABLE_WP_CRON ? 'off' : 'ON' );
$mail = new ReflectionFunction( 'wp_mail' );
printf( "wp_mail    %s\n", basename( $mail->getFileName() ) );
$r = wp_remote_head( 'https://example.com/' );
printf( "external   %s\n", is_wp_error( $r ) ? 'blocked (' . $r->get_error_message() . ')' : 'NOT BLOCKED' );
