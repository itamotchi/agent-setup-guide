<?php
/**
 * wp-local guard: loaded by WP-CLI (--require) before WordPress.
 * Part of wp-local (README.md beside this file): not edited where it is
 * installed, changed in the tool's master alone.
 *
 * A Local site is a copy of production, plugins and their credentials
 * included; these keep a wp-local run from reaching outside the Mac.
 * Defined first, so a later define in wp-config.php cannot undo them.
 */

define( 'WP_HTTP_BLOCK_EXTERNAL', true ); // WP HTTP API: own host and localhost only
define( 'WP_ACCESSIBLE_HOSTS', '' );      // no exceptions
define( 'DISABLE_WP_CRON', true );        // no cron spawn from this run

// Pluggable: WordPress defines wp_mail() only if it does not exist yet.
function wp_mail( $to, $subject, $message, $headers = '', $attachments = array() ) {
	$to = is_array( $to ) ? implode( ', ', $to ) : (string) $to;
	fwrite( STDERR, "wp-local: mail suppressed (to: {$to}; subject: {$subject})\n" );
	return true;
}
