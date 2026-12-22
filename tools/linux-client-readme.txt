Dragon Inspection Linux test client
==================================

Keep DragonInspection.x86_64 and DragonInspection.pck in the same folder.

Offline
-------
Run "Play Offline.sh" or:
  ./DragonInspection.x86_64

Online LAN playtest
-------------------
1. On the host machine, from the MMO3D2 project root:
     ./backend_v2/run.sh --online --bind <host-LAN-IP>
   The server listens on port 8088 by default. Allow TCP 8088 through the host firewall.
2. On each Linux PC, run:
     ./Play\ Online.sh <host-LAN-IP>
   or run "Play Online.sh" and type the host IP into the Server field.
3. Create a disposable test account, choose a character, and enter the world.
   Use separate characters for each player in the same region.

LAN traffic is unencrypted, so use disposable test passwords. For remote
friends, use a private VPN with 10.x/172.16-31.x/192.168.x addresses, or a
wss:// TLS endpoint. The client rejects ordinary public ws:// addresses.

If the executable bit was lost while copying:
  chmod +x DragonInspection.x86_64 "Play Offline.sh" "Play Online.sh"
