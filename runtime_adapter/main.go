// Typed containerd exit observer. Never deletes tasks or releases resources.
package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	client "github.com/containerd/containerd/v2/client"
	"github.com/containerd/containerd/v2/pkg/namespaces"
	"os"
	"time"
)

func main() {
	socket := flag.String("socket", "/run/containerd/containerd.sock", "containerd socket")
	ns := flag.String("namespace", "", "owned namespace")
	id := flag.String("id", "", "owned container ID")
	timeout := flag.Duration("timeout", 30*time.Second, "bounded RPC wait")
	flag.Parse()
	result := map[string]any{"status": "UNKNOWN", "namespace": *ns, "container_id": *id}
	err := func() error {
		if *ns == "" || *id == "" || flag.NArg() != 1 || flag.Arg(0) != "wait" {
			return fmt.Errorf("usage: adapter --namespace NS --id ID wait")
		}
		ctx, cancel := context.WithTimeout(namespaces.WithNamespace(context.Background(), *ns), *timeout)
		defer cancel()
		c, e := client.New(*socket)
		if e != nil {
			return e
		}
		defer c.Close()
		container, e := c.LoadContainer(ctx, *id)
		if e != nil {
			return e
		}
		task, e := container.Task(ctx, nil)
		if e != nil {
			return e
		}
		pid := task.Pid()
		ch, e := task.Wait(ctx)
		if e != nil {
			return e
		}
		select {
		case status, ok := <-ch:
			if !ok {
				return fmt.Errorf("exit observation channel closed without status")
			}
			code, at, e := status.Result()
			if e != nil {
				return e
			}
			result = map[string]any{"status": "EXITED", "exit_code": code, "exited_at": at, "namespace": *ns, "container_id": *id, "task_pid": pid}
			return nil
		case <-ctx.Done():
			return ctx.Err()
		}
	}()
	if err != nil {
		result["error"] = err.Error()
	}
	json.NewEncoder(os.Stdout).Encode(result)
	if err != nil {
		os.Exit(75)
	}
}
