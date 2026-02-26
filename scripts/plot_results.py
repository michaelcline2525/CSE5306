#!/usr/bin/env python3

import argparse
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", required=True)
    args = parser.parse_args()

    df = pd.read_csv(args.csv)

    # Use only successful rows
    df = df[df["ok"] == 1].copy()

    # Extract mode from label (micro_xxx or mono_xxx)
    df["mode"] = df["label"].str.split("_").str[0]

    # -----------------------------
    # 1) Throughput vs Concurrency
    # -----------------------------
    agg = (
        df.groupby(["mode", "concurrency", "num_bits"])
        .agg(
            throughput=("throughput_rps_all", "mean"),
            p95=("latency_ms", lambda x: x.quantile(0.95)),
        )
        .reset_index()
    )

    sns.set(style="whitegrid")

    plt.figure()
    sns.lineplot(data=agg, x="concurrency", y="throughput", hue="mode", marker="o")
    plt.title("Throughput vs Concurrency")
    plt.savefig("throughput_vs_concurrency.png", dpi=300)
    plt.close()

    # -----------------------------
    # 2) p95 Latency vs Concurrency
    # -----------------------------
    plt.figure()
    sns.lineplot(data=agg, x="concurrency", y="p95", hue="mode", marker="o")
    plt.title("p95 Latency vs Concurrency")
    plt.ylabel("Latency (ms)")
    plt.savefig("p95_latency_vs_concurrency.png", dpi=300)
    plt.close()

    # -----------------------------
    # 3) Latency vs Payload Size
    # -----------------------------
    size_agg = (
        df.groupby(["mode", "num_bits"])
        .agg(mean_latency=("latency_ms", "mean"))
        .reset_index()
    )

    plt.figure()
    sns.lineplot(data=size_agg, x="num_bits", y="mean_latency", hue="mode", marker="o")
    plt.title("Mean Latency vs Payload Size")
    plt.ylabel("Latency (ms)")
    plt.savefig("latency_vs_payload.png", dpi=300)
    plt.close()

    print("Plots generated:")
    print(" - throughput_vs_concurrency.png")
    print(" - p95_latency_vs_concurrency.png")
    print(" - latency_vs_payload.png")

if __name__ == "__main__":
    main()