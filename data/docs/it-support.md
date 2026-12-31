# IT Support Guide

This guide covers every error code used by the Larkfield Systems help desk.
The help desk is open Monday to Friday, 7:00 to 19:00, at extension 4357.

## Response Times

Critical tickets get a first reply within 15 minutes, day or night.
High priority tickets get a first reply within 1 hour.
Medium priority tickets get a first reply within 4 working hours.
Low priority tickets get a first reply within 2 working days.

## Passwords

Passwords must be at least 14 characters long and are changed every 180 days.
Five failed sign-ins lock the account for 30 minutes.
The last 10 passwords cannot be used again.

## Laptop Replacement

Laptops are replaced every 4 years. Tablets are replaced every 3 years.
Request an early replacement with form IT-130 and attach the ticket number that shows the fault.

## Lost or Stolen Devices

Report a lost or stolen device within 1 hour by calling extension 9111.
IT locks and erases the device remotely. A police report is needed for stolen laptops.

## VPN Errors

### VPN-4012
Meaning: Your security certificate has expired.

Fix: Open the Company Portal, choose Certificates, then click Renew. Reconnect after two minutes.

Priority: High

### VPN-4013
Meaning: The certificate is valid but was issued to a different laptop.

Fix: Delete the old certificate in the Company Portal and request a new one on the current laptop.

Priority: Medium

### VPN-4021
Meaning: The VPN client is older than the minimum version, 8.4.

Fix: Install the latest client from the Software Center and restart.

Priority: Medium

### VPN-4030
Meaning: Your account is locked.

Fix: Contact the help desk to unlock it. Do not keep retrying, because each attempt restarts the 30-minute timer.

Priority: High

### VPN-4044
Meaning: The network you are on blocks UDP port 4500, which is common in hotels.

Fix: Switch the client to TCP mode under Settings, Transport.

Priority: Low

### VPN-4051
Meaning: All address slots in the VPN pool are in use.

Fix: Wait five minutes and retry, or choose the backup gateway in the client.

Priority: High

### VPN-4067
Meaning: The laptop clock is more than five minutes out of sync.

Fix: Turn on automatic time in system settings, then reconnect.

Priority: Low

## Wi-Fi Errors

### WIFI-2001
Meaning: The saved Wi-Fi password is out of date after a password change.

Fix: Forget the network LARK-CORP and join it again with the new password.

Priority: Low

### WIFI-2008
Meaning: The laptop is not registered for the corporate network.

Fix: Register the device in the Company Portal. Until then, use LARK-GUEST.

Priority: Medium

### WIFI-2015
Meaning: The access point is at its limit of 60 devices.

Fix: Move closer to another access point or use a wired dock.

Priority: Medium

### WIFI-2023
Meaning: The wireless driver crashed after an update.

Fix: Roll back the driver from Device Manager and report the model to IT.

Priority: Medium

## Email Errors

### MAIL-5101
Meaning: The mailbox has reached its 50 GB limit.

Fix: Archive mail older than one year or empty Deleted Items.

Priority: Medium

### MAIL-5107
Meaning: An attachment is larger than 25 MB.

Fix: Upload the file to the shared drive and send a link.

Priority: Low

### MAIL-5119
Meaning: The message was held as suspected phishing.

Fix: Review it in the Quarantine page. Release it only if you were expecting it.

Priority: High

### MAIL-5126
Meaning: The distribution list accepts mail only from its members.

Fix: Ask the list owner to add you or to send the message for you.

Priority: Low

### MAIL-5140
Meaning: The calendar connection expired, so meetings do not sync.

Fix: Remove the account from the phone and add it again.

Priority: Low

## Sign-in Errors

### AUTH-3003
Meaning: The multi-factor code was wrong or expired.

Fix: Wait for a new code and check that the phone clock is automatic.

Priority: Low

### AUTH-3009
Meaning: The multi-factor phone was replaced and the old one is still registered.

Fix: Call the help desk with your employee number to reset the registration.

Priority: High

### AUTH-3016
Meaning: The password is older than 180 days.

Fix: Change it at the password page, then sign in to every device again.

Priority: Medium

### AUTH-3022
Meaning: The sign-in came from a country that is not on the approved list.

Fix: Submit form IT-118 at least three working days before travelling.

Priority: High

### AUTH-3031
Meaning: Single sign-on is not enabled for this application.

Fix: Ask the application owner to request access with form IT-104.

Priority: Medium

### AUTH-3038
Meaning: The account was disabled after 45 days without use.

Fix: Your manager must confirm that you still need it, then IT turns it back on.

Priority: Medium

## Printing Errors

### PRN-1002
Meaning: The print queue is stuck on a damaged file.

Fix: Cancel every job in the queue, then print the file again as a PDF.

Priority: Low

### PRN-1006
Meaning: Toner is below 5 percent.

Fix: Replace the cartridge from the supply cabinet and log it on form FAC-012.

Priority: Low

### PRN-1011
Meaning: Colour printing is restricted to approved teams.

Fix: Print in black and white, or ask your manager for colour access.

Priority: Low

### PRN-1019
Meaning: The badge reader on the printer did not recognise your badge.

Fix: Register the badge again at the reception desk.

Priority: Medium

## Storage Errors

### DISK-6004
Meaning: The laptop has less than 5 GB of free space.

Fix: Run Storage Cleanup and move large files to the shared drive.

Priority: Medium

### DISK-6010
Meaning: The shared folder is read-only for your group.

Fix: Ask the folder owner for edit rights. IT cannot grant them.

Priority: Low

### DISK-6018
Meaning: Drive encryption is paused, so the laptop is out of compliance.

Fix: Plug in the charger and choose Resume Encryption.

Priority: High

### DISK-6025
Meaning: The backup has not finished for seven days.

Fix: Leave the laptop on and connected overnight, then check the backup page.

Priority: High

### DISK-6033
Meaning: The drive reports hardware errors and may fail soon.

Fix: Stop using the laptop, save open work to the shared drive and request a replacement.

Priority: Critical

## Software Errors

### SOFT-7002
Meaning: No licence is free for this application.

Fix: Request a seat with form IT-109. Approval usually takes two working days.

Priority: Medium

### SOFT-7009
Meaning: The installer needs administrator rights.

Fix: Install it from the Software Center instead of from the website.

Priority: Low

### SOFT-7014
Meaning: The application is on the blocked list.

Fix: Use the approved alternative shown in the Software Center.

Priority: Medium

### SOFT-7021
Meaning: An update failed because the application was still open.

Fix: Close it completely, including the tray icon, and run the update again.

Priority: Low

### SOFT-7035
Meaning: The accounting system is in read-only mode for month-end closing.

Fix: Wait until closing ends, normally on the third working day of the month.

Priority: Medium

## Hardware Errors

### HW-8003
Meaning: The dock firmware is out of date, so monitors flicker.

Fix: Run Dock Updater from the Software Center with one monitor connected.

Priority: Low

### HW-8008
Meaning: The battery holds less than 60 percent of its original capacity.

Fix: Request a battery replacement with form IT-131.

Priority: Medium

### HW-8015
Meaning: The laptop shut down because it overheated.

Fix: Clear the vents and stop using it on soft surfaces. If it happens twice, bring it in.

Priority: High

### HW-8020
Meaning: The charger supplies less power than the laptop needs.

Fix: Use the 100-watt charger. The 65-watt model is only for tablets.

Priority: Low

### HW-8027
Meaning: The webcam is blocked by the privacy switch.

Fix: Slide the switch on the left side of the laptop until the white mark is hidden.

Priority: Low

## Security Errors

### SEC-9001
Meaning: Malware was found and isolated.

Fix: Disconnect from the network, leave the laptop on and call the security line at extension 9111.

Priority: Critical

### SEC-9005
Meaning: A USB drive was blocked.

Fix: Use the shared drive. Exceptions need form SEC-020 signed by the security team.

Priority: Medium

### SEC-9012
Meaning: Your password appeared in a public data leak.

Fix: Change it now and anywhere else you used it.

Priority: Critical

### SEC-9018
Meaning: A file marked Confidential was shared outside the company.

Fix: Remove the link and report it within one hour with form SEC-031.

Priority: Critical

### SEC-9026
Meaning: The laptop has missed two security updates.

Fix: Install the updates and restart. Access is blocked after 14 days.

Priority: High
