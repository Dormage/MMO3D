# The website, the public leaderboard and the admin panel. Shared by http and https.
DocumentRoot /var/www/mmobpg
<Directory /var/www/mmobpg>
    Options -Indexes
    AllowOverride None
    Require all granted
</Directory>

ProxyRequests Off
ProxyPass        "/api"   "http://127.0.0.1:9090/api"
ProxyPass        "/admin" "http://127.0.0.1:9090/admin"

# The admin panel has no login yet, and it can hand out gold and items. Only the
# addresses in mmobpg-admin-allow.inc get in.
<LocationMatch "^/(api|admin)">
    <RequireAll>
        Require expr "%{HTTP:Sec-Fetch-Site} != 'cross-site'"
        <RequireAny>
            Include /etc/apache2/mmobpg-admin-allow.inc
        </RequireAny>
    </RequireAll>
</LocationMatch>
<LocationMatch "^/api/leaderboard$">
    Require all granted
</LocationMatch>
