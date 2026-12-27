# The Windows side never sees the application payload in plaintext.
# The listener exists only while the parent holds this process's stdin pipe.
$ErrorActionPreference = 'Stop'
Add-Type -Language CSharp -TypeDefinition @'
using System;
using System.IO;
using System.Collections.Generic;
using System.Net;
using System.Net.Security;
using System.Net.Sockets;
using System.Security.Cryptography;
using System.Threading;
using System.Threading.Tasks;

public static class SignalRelay {
    static readonly SemaphoreSlim Slots = new SemaphoreSlim(12);

    static bool SameNetwork(IPAddress source, IPAddress local, IPAddress mask) {
        var a = source.GetAddressBytes();
        var b = local.GetAddressBytes();
        var m = mask.GetAddressBytes();
        for (int i = 0; i < 4; i++)
            if ((a[i] & m[i]) != (b[i] & m[i])) return false;
        return true;
    }

    static bool Probe(int port, string fingerprint) {
        using (var socket = new TcpClient()) {
            socket.SendTimeout = socket.ReceiveTimeout = 1500;
            if (!socket.ConnectAsync(IPAddress.Loopback, port).Wait(1500)) return false;
            using (var tls = new SslStream(socket.GetStream(), false, (s, cert, chain, errors) => {
                if (cert == null) return false;
                using (var hash = SHA256.Create()) {
                    var actual = BitConverter.ToString(hash.ComputeHash(cert.GetRawCertData())).Replace("-", "");
                    return actual == fingerprint;
                }
            })) {
                tls.AuthenticateAsClient("localhost");
                return tls.IsAuthenticated;
            }
        }
    }

    static async Task Relay(TcpClient incoming, int backend) {
        try {
            using (incoming)
            using (var outgoing = new TcpClient()) {
                await outgoing.ConnectAsync(IPAddress.Loopback, backend).ConfigureAwait(false);
                var src = incoming.GetStream();
                var dst = outgoing.GetStream();
                await Task.WhenAny(src.CopyToAsync(dst), dst.CopyToAsync(src)).ConfigureAwait(false);
            }
        } catch (IOException) {
        } catch (SocketException) {
        } catch (ObjectDisposedException) {
        } finally {
            Slots.Release();
        }
    }

    public static void Serve(string host, int port, int backend, string mask, string fingerprint) {
        var local = IPAddress.Parse(host);
        var subnet = IPAddress.Parse(mask);
        // Verify WSL localhost forwarding before opening the Windows listener.
        for (int attempt = 0; ; attempt++) {
            try { if (Probe(backend, fingerprint)) break; }
            catch (Exception) { if (attempt >= 3) throw; }
            if (attempt >= 3) throw new IOException("No matching WSL service");
            Thread.Sleep(350);
        }
        var listener = new TcpListener(local, port);
        listener.ExclusiveAddressUse = true;
        listener.Start(12);
        try {
            Console.WriteLine("READY");
            Console.Out.Flush();
            var done = Task.Run(() => Console.ReadLine());
            var running = new List<Task>();
            while (!done.Wait(35)) {
                if (!listener.Pending()) continue;
                var socket = listener.AcceptTcpClient();
                var peer = (IPEndPoint)socket.Client.RemoteEndPoint;
                if (!SameNetwork(peer.Address, local, subnet) || !Slots.Wait(0)) {
                    socket.Close();
                    continue;
                }
                running.RemoveAll(t => t.IsCompleted);
                running.Add(Relay(socket, backend));
            }
        } finally {
            listener.Stop();
        }
    }
}
'@
