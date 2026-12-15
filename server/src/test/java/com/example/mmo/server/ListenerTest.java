package com.example.mmo.server;

/** Parse the development listener configuration without opening any ports. */
public final class ListenerTest {
    private static void check(String host, int port, String... args) throws Exception {
        var address = NetworkServer.listener(args);
        if (!address.getAddress().getHostAddress().equals(host) || address.getPort() != port)
            throw new AssertionError(address);
    }

    private static void reject(String... args) throws Exception {
        try {
            NetworkServer.listener(args);
            throw new AssertionError("Unexpected listener " + String.join(" ",args));
        } catch (IllegalArgumentException expected) {
            // Invalid input must fail before navigation export and database startup.
        }
    }

    public static void main(String[] args) throws Exception {
        check("127.0.0.1",8088);
        check("127.0.0.1",9090,"9090");
        check("192.168.1.42",8088,"--bind","192.168.1.42");
        check("10.0.0.5",9090,"9090","--bind","10.0.0.5");
        check("172.31.0.5",8088,"--bind","172.31.0.5");
        reject("--bind","0.0.0.0");
        reject("--bind","172.32.0.1");
        reject("--bind","example.org");
        reject("--bind");
        reject("65536");
        System.out.println("Loopback defaults and private LAN listener options passed");
    }
}
